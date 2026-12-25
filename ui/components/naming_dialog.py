from typing import Callable, Dict, List

from PySide6.QtCore import Qt, QTimer
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QSpinBox, QTreeWidget, QTreeWidgetItem, QVBoxLayout, QWidget
)

from core.file_utils import OTHER_GROUP
from core.naming import (
    TRIM_CAPS_DIGITS, TRIM_DIGITS, TRIM_NONE, NamingRules, group_parts
)

# Separators offered as check boxes; anything else goes in the "other" field
COMMON_SEPARATORS = ("_", "-", ".", " ")


class NamingDialog(QDialog):
    """
    Edits a context's naming rules, with a live preview of how the current
    files would be grouped and a field to try a single name.
    """

    PREVIEW_DELAY_MS = 150

    def __init__(self, parent: QWidget, translation_func: Callable[[str], str],
                 rules: NamingRules, sample_names: List[str], context_name: str = ""):
        """
        Args:
            parent: The parent window.
            translation_func: Function to retrieve translated UI strings.
            rules: The rules to start from.
            sample_names: File names to preview the grouping on (may be empty).
            context_name: The context the rules belong to, shown in the title.
        """
        super().__init__(parent)
        self.t = translation_func
        self._names = sorted(set(sample_names), key=str.casefold)

        self.setWindowTitle(self.t("naming_title").format(context=context_name))
        self.resize(960, 600)

        self._preview_timer = QTimer(self)
        self._preview_timer.setSingleShot(True)
        self._preview_timer.setInterval(self.PREVIEW_DELAY_MS)
        self._preview_timer.timeout.connect(self.update_preview)

        layout = QHBoxLayout(self)
        layout.addLayout(self._build_rules_form(), 0)
        layout.addLayout(self._build_preview(), 1)

        self.set_rules(rules)
        self.update_preview()

    # --- Building ---
    def _build_rules_form(self) -> QVBoxLayout:
        column = QVBoxLayout()
        form = QFormLayout()

        sep_row = QHBoxLayout()
        self.sep_boxes: Dict[str, QCheckBox] = {}
        for sep in COMMON_SEPARATORS:
            box = QCheckBox(self.t("naming_sep_space") if sep == " " else f"«{sep}»")
            box.toggled.connect(self._changed)
            self.sep_boxes[sep] = box
            sep_row.addWidget(box)
        sep_row.addWidget(QLabel(self.t("naming_sep_other")))
        self.edit_other_seps = QLineEdit()
        self.edit_other_seps.setMaximumWidth(60)
        self.edit_other_seps.textChanged.connect(self._changed)
        sep_row.addWidget(self.edit_other_seps)
        sep_row.addStretch()
        form.addRow(self.t("naming_separators"), sep_row)

        self.cb_camel = QCheckBox(self.t("naming_camel"))
        self.cb_camel.toggled.connect(self._changed)
        form.addRow(self.cb_camel)

        self.spin_depth = QSpinBox()
        self.spin_depth.setRange(0, 20)
        self.spin_depth.setSpecialValueText(self.t("naming_unlimited"))
        self.spin_depth.valueChanged.connect(self._changed)
        form.addRow(self.t("naming_max_depth"), self.spin_depth)

        self.edit_stop_words = QLineEdit()
        self.edit_stop_words.textChanged.connect(self._changed)
        form.addRow(self.t("naming_stop_words"), self.edit_stop_words)

        self.cb_stop_number = QCheckBox(self.t("naming_stop_number"))
        self.cb_stop_number.toggled.connect(self._changed)
        form.addRow(self.cb_stop_number)

        short_row = QHBoxLayout()
        self.spin_short = QSpinBox()
        self.spin_short.setRange(0, 20)
        self.spin_short.setSpecialValueText(self.t("naming_off"))
        self.spin_short.setSuffix(self.t("naming_chars_suffix"))
        self.spin_short.valueChanged.connect(self._changed)
        self.spin_short_level = QSpinBox()
        self.spin_short_level.setRange(2, 20)
        self.spin_short_level.valueChanged.connect(self._changed)
        short_row.addWidget(self.spin_short)
        short_row.addWidget(QLabel(self.t("naming_from_level")))
        short_row.addWidget(self.spin_short_level)
        short_row.addStretch()
        form.addRow(self.t("naming_short"), short_row)

        self.combo_trim = QComboBox()
        for mode, key in ((TRIM_NONE, "naming_trim_none"), (TRIM_DIGITS, "naming_trim_digits"),
                          (TRIM_CAPS_DIGITS, "naming_trim_caps")):
            self.combo_trim.addItem(self.t(key), mode)
        self.combo_trim.currentIndexChanged.connect(self._changed)
        form.addRow(self.t("naming_trim"), self.combo_trim)

        self.cb_case = QCheckBox(self.t("naming_case"))
        self.cb_case.toggled.connect(self._changed)
        form.addRow(self.cb_case)

        column.addLayout(form)
        column.addStretch()

        buttons_row = QHBoxLayout()
        btn_reset = QPushButton(self.t("naming_reset"))
        btn_reset.clicked.connect(lambda: self.set_rules(NamingRules()))
        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("btn_cancel"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)
        buttons_row.addWidget(btn_reset)
        buttons_row.addStretch()
        buttons_row.addWidget(self.buttons)
        column.addLayout(buttons_row)
        return column

    def _build_preview(self) -> QVBoxLayout:
        column = QVBoxLayout()

        try_row = QHBoxLayout()
        try_row.addWidget(QLabel(self.t("naming_try")))
        self.edit_try = QLineEdit()
        self.edit_try.setPlaceholderText("spr_heroB_IdleA_01.png")
        self.edit_try.textChanged.connect(self._changed)
        try_row.addWidget(self.edit_try)
        column.addLayout(try_row)
        self.lbl_try = QLabel()
        self.lbl_try.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        column.addWidget(self.lbl_try)

        column.addWidget(QLabel(self.t("naming_preview")))
        self.lbl_stats = QLabel()
        self.lbl_stats.setWordWrap(True)
        column.addWidget(self.lbl_stats)
        self.tree = QTreeWidget()
        self.tree.setHeaderHidden(True)
        column.addWidget(self.tree)
        return column

    # --- Rules <-> controls ---
    def set_rules(self, rules: NamingRules) -> None:
        """Shows the given rules in the controls."""
        self._loading = True
        others = "".join(ch for ch in rules.separators if ch not in COMMON_SEPARATORS)
        for sep, box in self.sep_boxes.items():
            box.setChecked(sep in rules.separators)
        self.edit_other_seps.setText(others)
        self.cb_camel.setChecked(rules.split_camel_case)
        self.spin_depth.setValue(rules.max_depth)
        self.edit_stop_words.setText(", ".join(rules.stop_words))
        self.cb_stop_number.setChecked(rules.stop_at_number)
        self.spin_short.setValue(rules.short_part_length)
        self.spin_short_level.setValue(max(2, rules.short_part_from_level))
        self.combo_trim.setCurrentIndex(max(0, self.combo_trim.findData(rules.trim_suffix)))
        self.cb_case.setChecked(rules.case_insensitive)
        self._loading = False
        self._changed()

    def rules(self) -> NamingRules:
        """The rules as the controls currently set them."""
        separators = "".join(sep for sep, box in self.sep_boxes.items() if box.isChecked())
        for ch in self.edit_other_seps.text():
            if ch not in separators:
                separators += ch
        stop_words = [w.strip() for w in self.edit_stop_words.text().split(",") if w.strip()]
        return NamingRules(
            separators=separators,
            split_camel_case=self.cb_camel.isChecked(),
            max_depth=self.spin_depth.value(),
            stop_words=stop_words,
            stop_at_number=self.cb_stop_number.isChecked(),
            short_part_length=self.spin_short.value(),
            short_part_from_level=self.spin_short_level.value(),
            trim_suffix=self.combo_trim.currentData(),
            case_insensitive=self.cb_case.isChecked(),
        )

    # --- Preview ---
    def _changed(self, *args) -> None:
        if getattr(self, "_loading", False):
            return
        self.spin_short_level.setEnabled(self.spin_short.value() > 0)
        self._preview_timer.start()

    def update_preview(self) -> None:
        """Regroups the sample names with the current rules."""
        self._preview_timer.stop()
        rules = self.rules()

        sample = self.edit_try.text().strip()
        self.lbl_try.setText(" → ".join(group_parts(sample, rules)) if sample else "")

        self.tree.clear()
        if not self._names:
            self.lbl_stats.setText(self.t("naming_no_files"))
            return

        # Count files per group path; group nodes only, files are not listed
        root: Dict = {}
        counts: Dict[int, int] = {}
        for name in self._names:
            node = root
            for part in group_parts(name, rules):
                node = node.setdefault(part, {})
                counts[id(node)] = counts.get(id(node), 0) + 1

        self.lbl_stats.setText(self.t("naming_stats").format(
            files=len(self._names), top=len(root), other=OTHER_GROUP,
            other_count=counts.get(id(root.get(OTHER_GROUP)), 0) if OTHER_GROUP in root else 0,
        ))

        def add(parent, children: Dict, level: int) -> None:
            for name in sorted(children, key=str.casefold):
                child = children[name]
                item = QTreeWidgetItem([f"{name} ({counts[id(child)]})"])
                if isinstance(parent, QTreeWidget):
                    parent.addTopLevelItem(item)
                else:
                    parent.addChild(item)
                add(item, child, level + 1)
                item.setExpanded(level == 0)

        self.tree.setUpdatesEnabled(False)
        add(self.tree, root, 0)
        self.tree.setUpdatesEnabled(True)
