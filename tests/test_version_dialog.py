import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QDialogButtonBox

from ui.components.version_dialog import VersionDialog


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def test_ok_is_enabled_only_for_valid_input(app, tmp_path):
    versions = {"v1": str(tmp_path / "gone"), "v2": str(tmp_path)}
    dialog = VersionDialog(None, lambda key: key, versions, "v1")
    ok = dialog.buttons.button(QDialogButtonBox.StandardButton.Ok)

    assert not ok.isEnabled()
    assert dialog.lbl_error.text() == "err_v_path_missing"

    dialog.edit_path.setText(str(tmp_path))
    assert ok.isEnabled() and dialog.lbl_error.text() == ""

    dialog.edit_name.setText("v2")
    assert not ok.isEnabled() and dialog.lbl_error.text() == "err_v_name_taken"

    dialog.edit_name.setText(" renamed ")
    assert ok.isEnabled()
    assert (dialog.name(), dialog.path()) == ("renamed", str(tmp_path))
