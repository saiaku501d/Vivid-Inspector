import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from core.naming import TRIM_DIGITS, NamingRules
from ui.components.naming_dialog import NamingDialog

NAMES = ["Hero-Run-01.png", "Hero-Run-02.png", "Hero-Idle-01.png", "Goblin-Walk-01.png", "logo.png"]


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def top_level(dialog):
    return [dialog.tree.topLevelItem(i).text(0) for i in range(dialog.tree.topLevelItemCount())]


def test_controls_round_trip_the_rules(app):
    rules = NamingRules(separators="-. ~", split_camel_case=True, max_depth=3, stop_words=["x", "loop"],
                        stop_at_number=False, short_part_length=1, short_part_from_level=4,
                        trim_suffix=TRIM_DIGITS, case_insensitive=True)
    dialog = NamingDialog(None, lambda k: k, rules, [])
    assert dialog.rules() == rules


def test_preview_follows_the_rules(app):
    stats = {"naming_stats": "{files}|{top}|{other}|{other_count}"}
    dialog = NamingDialog(None, lambda k: stats.get(k, k), NamingRules(), NAMES)
    assert top_level(dialog) == ["Інше (5)"]
    assert dialog.lbl_stats.text() == "5|1|Інше|5"

    dialog.sep_boxes["-"].setChecked(True)
    dialog.update_preview()
    assert top_level(dialog) == ["Goblin (1)", "Hero (3)", "Інше (1)"]
    hero = dialog.tree.topLevelItem(1)
    assert [hero.child(i).text(0) for i in range(hero.childCount())] == ["Idle (1)", "Run (2)"]
    assert dialog.lbl_stats.text() == "5|3|Інше|1"


def test_try_a_name(app):
    dialog = NamingDialog(None, lambda k: k, NamingRules(), [])
    dialog.edit_try.setText("spr_heroB_IdleA_loop_3.png")
    dialog.update_preview()
    assert dialog.lbl_try.text() == "spr → hero → Idle"
    assert dialog.lbl_stats.text() == "naming_no_files"


def test_reset_restores_the_defaults(app):
    dialog = NamingDialog(None, lambda k: k, NamingRules(separators="-", max_depth=2), [])
    dialog.set_rules(NamingRules())
    assert dialog.rules() == NamingRules()
