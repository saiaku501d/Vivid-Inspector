from pathlib import Path
from typing import Callable, Dict

from PySide6.QtWidgets import (
    QDialog, QDialogButtonBox, QFileDialog, QFormLayout,
    QHBoxLayout, QLabel, QLineEdit, QPushButton, QWidget
)

from utils.config import validate_version


class VersionDialog(QDialog):
    """
    Dialog for editing a version: its name and the folder it points to.
    The OK button stays disabled while the input is invalid.
    """

    def __init__(self, parent: QWidget, translation_func: Callable[[str], str],
                 versions: Dict[str, str], name: str):
        """
        Args:
            parent: The parent window.
            translation_func: Function to retrieve translated UI strings.
            versions: The profile's versions (name -> folder path).
            name: The name of the version to edit.
        """
        super().__init__(parent)
        self.t = translation_func
        self._versions = versions
        self._old_name = name

        self.setWindowTitle(self.t("dlg_edit_v"))
        self.setMinimumWidth(520)

        self.edit_name = QLineEdit(name)
        self.edit_path = QLineEdit(versions.get(name, ""))
        btn_browse = QPushButton(self.t("btn_browse"))
        btn_browse.clicked.connect(self._browse)

        path_row = QHBoxLayout()
        path_row.addWidget(self.edit_path)
        path_row.addWidget(btn_browse)

        self.lbl_error = QLabel()
        self.lbl_error.setStyleSheet("color: #d32f2f;")
        self.lbl_error.setWordWrap(True)

        self.buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel
        )
        self.buttons.button(QDialogButtonBox.StandardButton.Cancel).setText(self.t("btn_cancel"))
        self.buttons.accepted.connect(self.accept)
        self.buttons.rejected.connect(self.reject)

        form = QFormLayout(self)
        form.addRow(self.t("lbl_v_name"), self.edit_name)
        form.addRow(self.t("lbl_v_path"), path_row)
        form.addRow(self.lbl_error)
        form.addRow(self.buttons)

        self.edit_name.textChanged.connect(self._validate)
        self.edit_path.textChanged.connect(self._validate)
        self._validate()

    def name(self) -> str:
        """Returns the entered version name."""
        return self.edit_name.text().strip()

    def path(self) -> str:
        """Returns the entered folder path."""
        return self.edit_path.text().strip()

    def _browse(self) -> None:
        """Opens a folder picker, starting from the nearest folder of the current path that still exists."""
        start = Path(self.path()) if self.path() else Path.home()
        while not start.is_dir() and start != start.parent:
            start = start.parent
        folder = QFileDialog.getExistingDirectory(self, self.t("lbl_v_path"), str(start))
        if folder:
            self.edit_path.setText(folder)

    def _validate(self) -> None:
        """Shows the first problem with the input and enables OK only when there is none."""
        error = validate_version(self._versions, self._old_name, self.name(), self.path())
        self.lbl_error.setText(self.t(error) if error else "")
        self.buttons.button(QDialogButtonBox.StandardButton.Ok).setEnabled(error is None)
