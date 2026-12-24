import os
import threading
import time

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QImage
from PySide6.QtWidgets import QApplication

from ui.components.gallery import (
    ENTRY_ROLE, GalleryEntry, GalleryModel, STATUS_ADDED, Thumbnail, ThumbnailLoader,
    decode_bucket, load_thumbnail,
)


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def save_png(path, width, height):
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(QColor("red"))
    assert image.save(str(path))
    return str(path)


def wait_for(condition, app, timeout=5):
    end = time.monotonic() + timeout
    while not condition():
        app.processEvents()
        if time.monotonic() > end:
            raise AssertionError("timed out")
        time.sleep(0.01)


def test_large_images_are_scaled_while_decoding(app, tmp_path):
    thumb = load_thumbnail(save_png(tmp_path / "big.png", 1000, 500), 128)
    assert thumb.image.size() == QSize(128, 64)
    assert thumb.original_size == QSize(1000, 500)


def test_small_images_keep_their_size(app, tmp_path):
    thumb = load_thumbnail(save_png(tmp_path / "small.png", 16, 24), 128)
    assert thumb.image.size() == QSize(16, 24)


def test_non_images_have_no_thumbnail(app, tmp_path):
    (tmp_path / "data.bin").write_bytes(b"\x00\x01 not an image")
    assert load_thumbnail(str(tmp_path / "data.bin"), 128).image is None


def test_decode_bucket():
    assert decode_bucket(48) == decode_bucket(128) == 128
    assert decode_bucket(129) == decode_bucket(256) == 256


class GatedLoader:
    """Fake decoder that waits until released, recording the order of requests."""

    def __init__(self):
        self.order = []
        self.release = threading.Event()

    def __call__(self, path, bucket):
        self.release.wait(5)
        self.order.append(path)
        return Thumbnail(QImage(4, 4, QImage.Format.Format_ARGB32), QSize(4, 4))


def test_loader_serves_newest_requests_first_and_caches(app):
    fake = GatedLoader()
    loader = ThumbnailLoader(workers=1, loader=fake)
    try:
        assert loader.get("first", 128) is None
        time.sleep(0.1)  # the worker takes "first" and waits
        for name in ("a", "b", "c"):
            assert loader.get(name, 128) is None
        fake.release.set()
        wait_for(lambda: len(fake.order) == 4, app)
        assert fake.order == ["first", "c", "b", "a"]
        wait_for(lambda: loader.get("a", 128) is not None, app)
        assert len(fake.order) == 4  # served from the cache, not decoded again
    finally:
        loader.shutdown()


def test_loader_drops_the_oldest_waiting_requests(app):
    fake = GatedLoader()
    loader = ThumbnailLoader(workers=1, loader=fake)
    loader.MAX_WAITING = 2
    try:
        loader.get("busy", 128)
        time.sleep(0.1)
        for name in ("old", "mid", "new"):
            loader.get(name, 128)
        fake.release.set()
        wait_for(lambda: len(fake.order) == 3, app)
        time.sleep(0.1)
        assert fake.order == ["busy", "new", "mid"]
        # A dropped request is made again when the cell is painted again
        assert loader.get("old", 128) is None
        wait_for(lambda: "old" in fake.order, app)
    finally:
        loader.shutdown()


def test_clear_forgets_thumbnails(app, tmp_path):
    path = save_png(tmp_path / "a.png", 8, 8)
    loader = ThumbnailLoader(workers=1)
    try:
        loader.get(path, 128)
        wait_for(lambda: loader.get(path, 128) is not None, app)
        loader.clear()
        assert loader.get(path, 128) is None
    finally:
        loader.shutdown()


def test_model_reports_loaded_thumbnails(app, tmp_path):
    path = save_png(tmp_path / "hero_idle.png", 300, 200)
    loader = ThumbnailLoader(workers=1)
    try:
        model = GalleryModel(loader, lambda key: key)
        model.set_entries([GalleryEntry("hero_idle.png", path, STATUS_ADDED)])
        changed = []
        model.dataChanged.connect(lambda top, bottom, roles: changed.append(top.row()))

        index = model.index(0)
        assert model.rowCount() == 1
        assert index.data(ENTRY_ROLE).status == STATUS_ADDED
        assert index.data(Qt.ItemDataRole.DecorationRole) is None  # asked for, not ready yet
        wait_for(lambda: changed, app)
        assert index.data(Qt.ItemDataRole.DecorationRole).image.size() == QSize(128, 85)
        assert "300 × 200 px" in index.data(Qt.ItemDataRole.ToolTipRole)
    finally:
        loader.shutdown()


def test_ctrl_c_copies_every_selected_name(app):
    from PySide6.QtCore import QItemSelectionModel
    from PySide6.QtTest import QTest
    from ui.components.gallery import GalleryPanel

    panel = GalleryPanel(lambda key: key)
    try:
        panel.show_entries(
            [GalleryEntry(f"spr_{i}.png" if i else "sub/spr_0.png", f"/missing/{i}.png", STATUS_ADDED) for i in range(5)],
            from_selection=True,
        )
        panel.view.setCurrentIndex(panel.model.index(2))  # Qt's own Ctrl+C would copy only this one
        selection = panel.view.selectionModel()
        for row in (3, 0):
            selection.select(panel.model.index(row), QItemSelectionModel.SelectionFlag.Select)

        QTest.keyClick(panel.view, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)

        assert QApplication.clipboard().text() == "spr_0.png\nspr_2.png\nspr_3.png"
    finally:
        panel.shutdown()
