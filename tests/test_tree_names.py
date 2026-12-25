import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from core.analyzer import AnalysisResult


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def window(app, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # settings.json is written to the working folder
    from ui.main_window import SpriteComparerApp

    old = {k: tmp_path / "old" / k for k in [
        "spr_weapon_greatsword_0.png", "spr_weapon_axe_0.png", "spr_item_potion_0.png", "logo.png", "banner.png",
    ]}
    new = {k: tmp_path / "new" / k for k in [
        "spr_weapon_greatsword_0.png", "spr_weapon_bow_0.png", "spr_item_potion_0.png",
        "spr_item_key_0.png", "logo.png", "banner.png", "hero (1)_idle.png", "spr_weapon_axe_1.png",
    ]}
    w = SpriteComparerApp()
    w.analysis_data = AnalysisResult(
        files_old_map=old,
        files_new_map=new,
        common_files={"spr_weapon_greatsword_0.png", "spr_item_potion_0.png", "logo.png", "banner.png"},
        added_files={"spr_weapon_bow_0.png", "spr_item_key_0.png", "hero (1)_idle.png", "spr_weapon_axe_1.png"},
        deleted_files={"spr_weapon_axe_0.png"},
    )
    w.has_data = True
    w.is_single_mode = False
    w.cb_state_com.setChecked(True)
    w.refresh_view()
    yield w
    w.gallery.shutdown()


def items(w):
    stack = [w.tree.topLevelItem(i) for i in range(w.tree.topLevelItemCount())]
    while stack:
        item = stack.pop()
        yield item
        stack.extend(item.child(i) for i in range(item.childCount()))


def find(w, text):
    return next(item for item in items(w) if item.text(0) == text)


def find_group(w, name):
    return next(item for item in items(w) if item.text(0).startswith(name + " ("))


def test_full_path_of_a_file_is_its_name(window):
    item = find(window, "spr_weapon_greatsword_0.png")
    assert window.get_full_path_str(item) == "spr_weapon_greatsword_0.png"


def test_full_path_of_a_group_joins_the_prefixes(window):
    assert window.get_full_path_str(find_group(window, "weapon")) == "spr_weapon"
    assert window.get_full_path_str(find_group(window, "spr")) == "spr"


def test_full_path_skips_status_groups(window):
    status_groups = [i for i in items(window) if i.text(0).startswith((window.t("cb_add"), window.t("cb_del")))]
    assert status_groups
    for group in status_groups:
        assert group.parent().text(0).startswith("axe (")
        assert window.get_full_path_str(group) == "spr_weapon_axe"
        for i in range(group.childCount()):
            child = group.child(i)
            assert window.get_full_path_str(child) == child.text(0)


def test_full_path_skips_the_other_group(window):
    other = find_group(window, "Інше")
    assert window.get_full_path_str(find(window, "logo.png")) == "logo.png"
    assert window.get_full_path_str(other) == "Інше"  # nothing to join: the group's own name


def test_local_name_keeps_brackets_in_file_names(window):
    item = find(window, "hero (1)_idle.png")
    assert window.item_name(item) == "hero (1)_idle.png"
    assert window.item_name(find_group(window, "weapon")) == "weapon"


def test_copy_names_puts_one_name_per_line_on_the_clipboard(window):
    selection = [find(window, "spr_weapon_greatsword_0.png"), find_group(window, "weapon")]
    window.copy_names(selection, full_path=True)
    assert QApplication.clipboard().text() == "spr_weapon_greatsword_0.png\nspr_weapon"
    window.copy_names(selection, full_path=False)
    assert QApplication.clipboard().text() == "spr_weapon_greatsword_0.png\nweapon"


def test_ctrl_c_copies_full_paths_of_the_selection_in_tree_order(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    window.tree.clearSelection()
    # Selected bottom-up: the copy still follows the tree order
    find(window, "spr_weapon_greatsword_0.png").setSelected(True)
    find_group(window, "item").setSelected(True)
    QApplication.clipboard().clear()

    QTest.keyClick(window.tree, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)

    assert QApplication.clipboard().text() == "spr_item\nspr_weapon_greatsword_0.png"


def test_ctrl_c_with_nothing_selected_copies_nothing(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    window.tree.clearSelection()
    QApplication.clipboard().setText("before")
    QTest.keyClick(window.tree, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QApplication.clipboard().text() == "before"


def test_ctrl_c_in_a_filter_field_still_copies_its_text(window):
    from PySide6.QtCore import Qt
    from PySide6.QtTest import QTest

    window.table_include.add_row("hero_idle")
    field = window.table_include.rows[-1]["le"]
    field.selectAll()
    QTest.keyClick(field, Qt.Key.Key_C, Qt.KeyboardModifier.ControlModifier)
    assert QApplication.clipboard().text() == "hero_idle"


def test_context_naming_rules_regroup_the_tree(window, monkeypatch):
    import json
    from ui.components.naming_dialog import NamingDialog

    def accept_with_dash(self):
        self.sep_boxes["_"].setChecked(False)
        self.sep_boxes["-"].setChecked(True)
        return NamingDialog.DialogCode.Accepted

    monkeypatch.setattr(NamingDialog, "exec", accept_with_dash)
    for name in ("ui-btn-ok.png", "ui-btn-cancel.png"):
        window.analysis_data.files_new_map[name] = window.analysis_data.files_new_map["logo.png"]
        window.analysis_data.added_files.add(name)

    assert window.edit_naming_rules()

    assert window.naming_rules().separators == "-"
    assert find_group(window, "ui")  # grouped by "-" now
    assert window.get_full_path_str(find_group(window, "btn")) == "ui-btn"
    saved = json.load(open("settings.json", encoding="utf-8"))
    assert saved["profiles"][window.current_profile_name]["naming"]["separators"] == "-"


def test_rename_search_is_a_context_setting(window):
    import json
    assert window.cb_renames.isChecked()
    window.cb_renames.setChecked(False)
    assert window.lbl_renames_note.isHidden()
    assert not window.detect_renames()
    saved = json.load(open("settings.json", encoding="utf-8"))
    assert saved["profiles"][window.current_profile_name]["detect_renames"] is False

    window.cb_renames.setChecked(True)
    assert not window.lbl_renames_note.isHidden()


def test_summary_shows_when_renames_were_not_searched(window):
    window.analysis_data.detect_renames = False
    window.refresh_view()
    assert window.t("stat_ren_off") in window.label_summary.text()
    assert not window.cb_state_ren.isEnabled()

    window.analysis_data.detect_renames = True
    window.analysis_data.hashed_files, window.analysis_data.cached_hashes = 20, 15
    window.refresh_view()
    assert window.cb_state_ren.isEnabled()
    assert window.t("stat_hashed").format(count=20, cached=15) in window.label_summary.text()
