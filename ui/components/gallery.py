import math
import threading
from collections import OrderedDict, deque
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Deque, Dict, List, Optional, Set, Tuple

from PyQt6.QtCore import (
    QAbstractListModel, QEvent, QModelIndex, QObject, QPoint, QRect, QSize, Qt, QUrl, pyqtSignal
)
from PyQt6.QtGui import (
    QBrush, QColor, QDesktopServices, QImage, QImageReader, QKeySequence, QPainter, QPen, QPixmap
)
from PyQt6.QtWidgets import (
    QApplication, QHBoxLayout, QLabel, QListView, QMenu, QSlider, QStyle,
    QStyledItemDelegate, QStyleOptionViewItem, QVBoxLayout, QWidget
)

from core.file_utils import file_name

# File statuses, as the tree shows them
STATUS_DELETED = "deleted"
STATUS_ADDED = "added"
STATUS_RENAMED = "renamed"
STATUS_COMMON = "common"

STATUS_COLORS = {
    STATUS_DELETED: QColor("red"),
    STATUS_ADDED: QColor("green"),
    STATUS_RENAMED: QColor("#1976d2"),
    STATUS_COMMON: QColor("gray"),
}

THUMB_MIN, THUMB_MAX, THUMB_DEFAULT = 48, 256, 112

ENTRY_ROLE = Qt.ItemDataRole.UserRole + 1


@dataclass(frozen=True)
class GalleryEntry:
    """One file shown in the gallery."""
    key: str
    path: str
    status: str
    old_name: Optional[str] = None  # for renamed files


@dataclass(frozen=True)
class Thumbnail:
    """A decoded thumbnail; image is None when the file is not a readable image."""
    image: Optional[QImage]
    original_size: QSize


def decode_bucket(thumb_size: int) -> int:
    """Thumbnails are decoded at one of two sizes, so moving the size slider does not reload them all."""
    return 128 if thumb_size <= 128 else THUMB_MAX


def load_thumbnail(path: str, bucket: int) -> Thumbnail:
    """
    Reads an image no larger than bucket x bucket. Large images are scaled while
    they are decoded; small ones keep their size so they can be scaled up sharply.
    Safe to call from any thread.
    """
    reader = QImageReader(path)
    reader.setAutoTransform(True)
    size = reader.size()
    if size.isValid() and (size.width() > bucket or size.height() > bucket):
        scaled = size.scaled(bucket, bucket, Qt.AspectRatioMode.KeepAspectRatio)
        reader.setScaledSize(QSize(max(1, scaled.width()), max(1, scaled.height())))
    image = reader.read()
    if image.isNull():
        return Thumbnail(None, QSize())
    return Thumbnail(image, size if size.isValid() else image.size())


class ThumbnailLoader(QObject):
    """
    Decodes thumbnails in background threads and keeps them in a memory-bounded cache.

    Requests are served newest first, since the newest are the ones on screen;
    when too many are waiting, the oldest are dropped and asked again if they
    come back into view.
    """

    ready = pyqtSignal(str, int)  # path, bucket

    MAX_WAITING = 300
    CACHE_BYTES = 160 * 1024 * 1024

    def __init__(self, workers: int = 4, loader: Callable[[str, int], Thumbnail] = load_thumbnail):
        super().__init__()
        self._load = loader
        self._lock = threading.Condition()
        self._waiting: Deque[Tuple[str, int]] = deque()
        self._pending: Set[Tuple[str, int]] = set()
        self._cache: "OrderedDict[Tuple[str, int], Thumbnail]" = OrderedDict()
        self._cache_bytes = 0
        self._generation = 0
        self._stopped = False
        self._threads = [
            threading.Thread(target=self._work, name=f"thumbnails-{i}", daemon=True)
            for i in range(workers)
        ]
        for thread in self._threads:
            thread.start()

    def get(self, path: str, bucket: int) -> Optional[Thumbnail]:
        """Returns the cached thumbnail, or None after asking for it to be loaded."""
        key = (path, bucket)
        with self._lock:
            thumb = self._cache.get(key)
            if thumb is not None:
                self._cache.move_to_end(key)
                return thumb
            if key not in self._pending:
                self._pending.add(key)
                self._waiting.append(key)
                while len(self._waiting) > self.MAX_WAITING:
                    self._pending.discard(self._waiting.popleft())
                self._lock.notify()
        return None

    def clear(self) -> None:
        """Forgets cached thumbnails and waiting requests, e.g. after files changed."""
        with self._lock:
            self._generation += 1
            self._waiting.clear()
            self._pending.clear()
            self._cache.clear()
            self._cache_bytes = 0

    def shutdown(self) -> None:
        """Stops the worker threads."""
        with self._lock:
            self._stopped = True
            self._waiting.clear()
            self._lock.notify_all()
        for thread in self._threads:
            thread.join(timeout=2)

    def _work(self) -> None:
        while True:
            with self._lock:
                while not self._waiting and not self._stopped:
                    self._lock.wait()
                if self._stopped:
                    return
                key = self._waiting.pop()  # newest first
                generation = self._generation
            try:
                thumb = self._load(*key)
            except Exception:
                thumb = Thumbnail(None, QSize())
            with self._lock:
                if self._stopped:
                    return
                if generation != self._generation or key not in self._pending:
                    continue
                self._pending.discard(key)
                self._cache[key] = thumb
                self._cache_bytes += thumb.image.sizeInBytes() if thumb.image else 0
                while self._cache_bytes > self.CACHE_BYTES and len(self._cache) > 1:
                    _, old = self._cache.popitem(last=False)
                    self._cache_bytes -= old.image.sizeInBytes() if old.image else 0
            self.ready.emit(*key)


class GalleryModel(QAbstractListModel):
    """List model of gallery entries; thumbnails are asked for only when a cell is painted."""

    def __init__(self, loader: ThumbnailLoader, translation_func: Callable[[str], str]):
        super().__init__()
        self._loader = loader
        self.t = translation_func
        self._entries: List[GalleryEntry] = []
        self._rows_by_path: Dict[str, List[int]] = {}
        self.thumb_size = THUMB_DEFAULT
        loader.ready.connect(self._on_ready)

    def set_entries(self, entries: List[GalleryEntry]) -> None:
        self.beginResetModel()
        self._entries = entries
        self._rows_by_path = {}
        for row, entry in enumerate(entries):
            self._rows_by_path.setdefault(entry.path, []).append(row)
        self.endResetModel()

    def entries(self) -> List[GalleryEntry]:
        return self._entries

    def set_thumb_size(self, size: int) -> None:
        self.thumb_size = size
        self.layoutChanged.emit()

    def rowCount(self, parent: QModelIndex = QModelIndex()) -> int:
        return 0 if parent.isValid() else len(self._entries)

    def data(self, index: QModelIndex, role: int = Qt.ItemDataRole.DisplayRole):
        if not index.isValid():
            return None
        entry = self._entries[index.row()]
        if role == Qt.ItemDataRole.DisplayRole:
            return entry.key
        if role == Qt.ItemDataRole.DecorationRole:
            return self._loader.get(entry.path, decode_bucket(self.thumb_size))
        if role == Qt.ItemDataRole.ToolTipRole:
            lines = [entry.key]
            if entry.old_name:
                lines[0] += self.t("renamed_tag").format(entry.old_name)
            thumb = self._loader.get(entry.path, decode_bucket(self.thumb_size))
            if thumb and thumb.original_size.isValid():
                lines.append(f"{thumb.original_size.width()} × {thumb.original_size.height()} px")
            lines.append(entry.path)
            return "\n".join(lines)
        if role == ENTRY_ROLE:
            return entry
        return None

    def _on_ready(self, path: str, bucket: int) -> None:
        if bucket != decode_bucket(self.thumb_size):
            return
        for row in self._rows_by_path.get(path, []):
            index = self.index(row)
            self.dataChanged.emit(index, index, [Qt.ItemDataRole.DecorationRole])


class GalleryDelegate(QStyledItemDelegate):
    """Paints a cell: the thumbnail on a checkerboard, a frame in the status colour, and the name."""

    PADDING = 6

    def __init__(self, model: GalleryModel, parent=None):
        super().__init__(parent)
        self._model = model
        self._checker: Optional[QPixmap] = None

    def sizeHint(self, option: QStyleOptionViewItem, index: QModelIndex) -> QSize:
        side = self._model.thumb_size + 2 * self.PADDING
        return QSize(side, side + option.fontMetrics.height() + self.PADDING)

    def paint(self, painter: QPainter, option: QStyleOptionViewItem, index: QModelIndex) -> None:
        entry: GalleryEntry = index.data(ENTRY_ROLE)
        rect = option.rect
        painter.save()

        if option.state & QStyle.StateFlag.State_Selected:
            painter.fillRect(rect, option.palette.highlight())

        size = self._model.thumb_size
        area = QRect(rect.x() + self.PADDING, rect.y() + self.PADDING, size, size)
        painter.fillRect(area, QBrush(self._checkerboard()))

        thumb: Optional[Thumbnail] = index.data(Qt.ItemDataRole.DecorationRole)
        if thumb is None:
            painter.setPen(option.palette.color(option.palette.ColorRole.PlaceholderText))
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, "…")
        elif thumb.image is None:
            painter.fillRect(area, option.palette.window())
            painter.setPen(option.palette.color(option.palette.ColorRole.Text))
            extension = Path(entry.key).suffix.upper() or "?"
            painter.drawText(area, Qt.AlignmentFlag.AlignCenter, extension)
        else:
            self._draw_image(painter, thumb.image, area)

        painter.setPen(QPen(STATUS_COLORS.get(entry.status, QColor("gray")), 2))
        painter.drawRect(area.adjusted(-1, -1, 0, 0))

        text_rect = QRect(rect.x() + 2, area.bottom() + 3, rect.width() - 4, option.fontMetrics.height())
        painter.setPen(option.palette.color(
            option.palette.ColorRole.HighlightedText if option.state & QStyle.StateFlag.State_Selected
            else option.palette.ColorRole.Text
        ))
        caption = option.fontMetrics.elidedText(file_name(entry.key), Qt.TextElideMode.ElideMiddle, text_rect.width())
        painter.drawText(text_rect, Qt.AlignmentFlag.AlignHCenter, caption)
        painter.restore()

    @staticmethod
    def _draw_image(painter: QPainter, image: QImage, area: QRect) -> None:
        factor = min(area.width() / image.width(), area.height() / image.height())
        smooth = factor < 1
        if not smooth:
            factor = max(1, math.floor(factor))  # whole steps keep small sprites sharp
        width, height = max(1, int(image.width() * factor)), max(1, int(image.height() * factor))
        target = QRect(0, 0, width, height)
        target.moveCenter(area.center())
        painter.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, smooth)
        painter.drawImage(target, image)

    def _checkerboard(self) -> QPixmap:
        if self._checker is None:
            self._checker = QPixmap(16, 16)
            self._checker.fill(QColor("#ffffff"))
            p = QPainter(self._checker)
            p.fillRect(0, 0, 8, 8, QColor("#e4e4e4"))
            p.fillRect(8, 8, 8, 8, QColor("#e4e4e4"))
            p.end()
        return self._checker


class GalleryPanel(QWidget):
    """
    Grid of thumbnails for the files chosen in the results tree.

    Double click opens a file; the context menu can open, copy names, or
    add names to the include/exclude filters.
    """

    # (file name, True for include / False for exclude)
    add_filter_requested = pyqtSignal(str, bool)
    thumb_size_changed = pyqtSignal(int)

    def __init__(self, translation_func: Callable[[str], str]):
        super().__init__()
        self.t = translation_func
        self._selection_mode = False

        self.loader = ThumbnailLoader()
        self.model = GalleryModel(self.loader, translation_func)

        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)

        header = QHBoxLayout()
        self.lbl_count = QLabel()
        self.lbl_size = QLabel()
        self.slider = QSlider(Qt.Orientation.Horizontal)
        self.slider.setRange(THUMB_MIN, THUMB_MAX)
        self.slider.setValue(THUMB_DEFAULT)
        self.slider.setFixedWidth(140)
        self.slider.valueChanged.connect(self.set_thumb_size)
        header.addWidget(self.lbl_count, 1)
        header.addWidget(self.lbl_size)
        header.addWidget(self.slider)
        layout.addLayout(header)

        self.view = QListView()
        self.view.setModel(self.model)
        self.view.setItemDelegate(GalleryDelegate(self.model, self.view))
        self.view.setViewMode(QListView.ViewMode.IconMode)
        self.view.setResizeMode(QListView.ResizeMode.Adjust)
        self.view.setMovement(QListView.Movement.Static)
        self.view.setUniformItemSizes(True)
        self.view.setLayoutMode(QListView.LayoutMode.Batched)
        self.view.setBatchSize(500)
        self.view.setSpacing(2)
        self.view.setSelectionMode(QListView.SelectionMode.ExtendedSelection)
        self.view.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
        self.view.customContextMenuRequested.connect(self._show_menu)
        self.view.doubleClicked.connect(lambda index: self._open(index.data(ENTRY_ROLE)))
        self.view.installEventFilter(self)  # Ctrl+C copies every selected name
        layout.addWidget(self.view)

        self.retranslate()

    def retranslate(self) -> None:
        self.lbl_size.setText(self.t("gallery_size"))
        self._update_count()

    def show_entries(self, entries: List[GalleryEntry], from_selection: bool) -> None:
        """Shows the given files; from_selection says whether they come from the tree selection."""
        self._selection_mode = from_selection
        self.model.set_entries(entries)
        self._update_count()

    def set_thumb_size(self, size: int) -> None:
        size = max(THUMB_MIN, min(THUMB_MAX, size))
        if self.slider.value() != size:
            self.slider.setValue(size)  # calls back here
            return
        self.model.set_thumb_size(size)
        self.view.doItemsLayout()
        self.thumb_size_changed.emit(size)

    def clear_cache(self) -> None:
        self.loader.clear()
        self.view.viewport().update()

    def shutdown(self) -> None:
        self.loader.shutdown()

    def _update_count(self) -> None:
        count = len(self.model.entries())
        if count == 0:
            text = self.t("gallery_empty")
        elif self._selection_mode:
            text = self.t("gallery_selected").format(count=count)
        else:
            text = self.t("gallery_all").format(count=count)
        self.lbl_count.setText(text)

    def copy_selected(self) -> None:
        """Copies the names of the selected files, one per line."""
        entries = self._selected_entries()
        if entries:
            QApplication.clipboard().setText("\n".join(file_name(e.key) for e in entries))

    def eventFilter(self, obj, event) -> bool:
        # Qt's own Ctrl+C in a list view copies only the current item
        if obj is self.view and event.type() == QEvent.Type.KeyPress and event.matches(QKeySequence.StandardKey.Copy):
            self.copy_selected()
            return True
        return super().eventFilter(obj, event)

    def _selected_entries(self) -> List[GalleryEntry]:
        rows = sorted(index.row() for index in self.view.selectionModel().selectedIndexes())
        return [self.model.entries()[row] for row in rows]

    def _open(self, entry: Optional[GalleryEntry]) -> None:
        if entry and Path(entry.path).exists():
            QDesktopServices.openUrl(QUrl.fromLocalFile(entry.path))

    def _show_menu(self, position: QPoint) -> None:
        entries = self._selected_entries()
        if not entries:
            return
        menu = QMenu(self)
        action_open = menu.addAction(self.t("ctx_view"))
        action_copy = menu.addAction(self.t("ctx_copy_names"))
        action_copy.setShortcut(QKeySequence(QKeySequence.StandardKey.Copy))  # shown as a hint
        menu.addSeparator()
        action_inc = menu.addAction(self.t("ctx_inc"))
        action_exc = menu.addAction(self.t("ctx_exc"))

        action = menu.exec(self.view.viewport().mapToGlobal(position))
        if action == action_open:
            self._open(entries[0])
        elif action == action_copy:
            self.copy_selected()
        elif action in (action_inc, action_exc):
            for entry in entries:
                self.add_filter_requested.emit(file_name(entry.key), action == action_inc)
