import json
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication, QInputDialog, QMessageBox

from core.analyzer import AnalysisResult


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def open_window(app, tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)  # settings.json is written to the working folder
    from ui.main_window import SpriteComparerApp
    windows = []

    def open_(settings=None):
        if settings is not None:
            (tmp_path / "settings.json").write_text(json.dumps(settings), encoding="utf-8")
        windows.append(SpriteComparerApp())
        return windows[-1]

    yield open_
    for w in windows:
        w.gallery.shutdown()


def contexts(*names, **extra):
    profiles = {n: {"versions": {}, "last_v1": "", "last_v2": ""} for n in names}
    return {"language": "en", "current_profile": names[0], "profiles": profiles, **extra}


def shown(w):
    return w.table_include.get_active_filters(), w.table_exclude.get_active_filters(), w.cb_capital.isChecked()


def test_each_context_keeps_its_own_filters(open_window):
    w = open_window(contexts("A", "B"))
    w.table_include.add_row("spr")
    w.table_exclude.add_row("old")
    w.cb_capital.setChecked(True)

    w.combo_profile.setCurrentText("B")
    assert shown(w) == ([], [], False)
    w.table_include.add_row("ui")

    w.combo_profile.setCurrentText("A")
    assert shown(w) == (["spr"], ["old"], True)
    w.combo_profile.setCurrentText("B")
    assert shown(w) == (["ui"], [], False)


def test_filters_of_every_context_survive_a_restart(open_window):
    w = open_window(contexts("A", "B"))
    w.table_include.add_row("spr")
    w.table_include.add_row("unused", False)
    w.combo_profile.setCurrentText("B")
    w.table_exclude.add_row("tmp")
    w.table_exclude.cb_global.setChecked(False)
    w.close()

    again = open_window()
    assert again.current_profile_name == "B"
    assert again.table_exclude.to_dict() == {"global": False, "items": [{"text": "tmp", "active": True}]}
    again.combo_profile.setCurrentText("A")
    assert again.table_include.to_dict()["items"] == [
        {"text": "spr", "active": True}, {"text": "unused", "active": False}]


def test_a_new_context_starts_without_filters(open_window, monkeypatch):
    w = open_window(contexts("A"))
    w.table_include.add_row("spr")
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("New", True))
    w.add_profile()
    assert w.current_profile_name == "New"
    assert shown(w) == ([], [], False)


def test_renaming_a_context_keeps_its_filters(open_window, monkeypatch):
    w = open_window(contexts("A", "B"))
    w.table_include.add_row("spr")  # not saved yet
    monkeypatch.setattr(QInputDialog, "getText", lambda *a, **k: ("Renamed", True))
    w.rename_profile()
    assert w.current_profile_name == "Renamed"
    assert shown(w)[0] == ["spr"]
    assert list(w.config.get("profiles")) == ["B", "Renamed"]


@pytest.mark.parametrize("names", [("A", "B"), ("Default Game",)])
def test_filters_of_a_deleted_context_are_gone(open_window, monkeypatch, names):
    w = open_window(contexts(*names))
    w.table_include.add_row("spr")
    monkeypatch.setattr(QMessageBox, "question", lambda *a, **k: QMessageBox.StandardButton.Yes)
    w.delete_profile()
    assert w.current_profile_name == (names[1] if len(names) > 1 else "Default Game")
    assert shown(w) == ([], [], False)


def test_an_edit_just_before_switching_applies_to_its_own_context(open_window):
    w = open_window(contexts("A", "B"))
    names = {"spr_a.png", "ui_b.png"}
    w.analysis_data = AnalysisResult(files_old_map=dict.fromkeys(names, ""), files_new_map=dict.fromkeys(names, ""),
                                     common_files=names)
    w.has_data = True
    w.refresh_view()
    w.table_include.add_row("spr")  # the refresh waits for a pause in typing
    assert w._refresh_timer.isActive()

    w.combo_profile.setCurrentText("B")
    assert not w._refresh_timer.isActive()
    assert [entry.key for entry in w.gallery.model.entries()] == ["spr_a.png"]


def test_old_shared_filters_go_to_the_last_open_context(open_window, tmp_path):
    spr = {"global": True, "items": [{"text": "spr", "active": True}]}
    settings = contexts("A", "B", filters_in=spr, filters_out={"global": True, "items": []})
    settings["current_profile"] = "B"
    w = open_window(settings)
    assert shown(w)[0] == ["spr"]
    w.combo_profile.setCurrentText("A")
    assert shown(w)[0] == []
    w.close()
    saved = json.loads((tmp_path / "settings.json").read_text(encoding="utf-8"))
    assert "filters_in" not in saved and "filters_out" not in saved
    assert saved["profiles"]["B"]["filters_in"] == spr


def test_old_shared_filters_survive_a_missing_current_context(open_window):
    spr = {"global": True, "items": [{"text": "spr", "active": True}]}
    settings = contexts("A", "B", filters_in=spr)
    settings["current_profile"] = "Gone"
    w = open_window(settings)
    assert w.current_profile_name == "A"
    assert shown(w)[0] == ["spr"]
