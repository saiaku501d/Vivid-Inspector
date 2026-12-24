import itertools
import re

import pytest

from core.file_utils import OTHER_GROUP
from core.naming import (
    DEFAULT_RULES, TRIM_DIGITS, TRIM_NONE, NamingRules, group_parts, split_camel_case, split_name,
)


def legacy_parts(filename):
    """The grouping before naming rules existed, kept to check the defaults against."""
    name = filename.rsplit('/', 1)[-1].rsplit('.', 1)[0]
    parts = name.split('_')
    if len(parts) == 1:
        return ["Інше"]
    path = [parts[0]]
    noise_words = {'old', 'new', 'blink', 'alt', 'intro', 'loop'}
    for p in parts[1:]:
        if p.isdigit() or (len(p) <= 2 and len(path) >= 2) or p.lower() in noise_words:
            break
        clean_p = re.sub(r'[A-Z0-9]+$', '', p)
        path.append(clean_p if clean_p else p)
    return path


TOKENS = ["spr", "bg", "ui", "hero", "heroB", "IdleA", "Idle2", "HP", "FX2", "a", "bb", "ok",
          "0", "01", "loop", "Old", "new", "greatsword", "Button", "x1"]


def test_defaults_match_the_original_grouping():
    names = []
    for n in range(1, 5):
        for combo in itertools.product(TOKENS, repeat=n):
            names.append("_".join(combo) + ".png")
    names += ["logo.png", "sub/spr_hero_idle_0.png", "spr_hero.idle.png", "noext_name"]
    assert len(names) > 160_000
    mismatches = [n for n in names if group_parts(n) != legacy_parts(n)]
    assert mismatches == []


def test_doubled_separators_make_no_empty_groups():
    assert group_parts("spr__hero_idle.png") == ["spr", "hero", "idle"]


@pytest.mark.parametrize("name, separators, expected", [
    ("Hero-Run-01.png", "-", ["Hero", "Run"]),
    ("enemies.goblin.walk.png", ".", ["enemies", "goblin", "walk"]),
    ("ui button hover.png", " ", ["ui", "button", "hover"]),
    ("spr_hero-idle.png", "_-", ["spr", "hero", "idle"]),
    ("spr_hero-idle.png", "_", ["spr", "hero-idle"]),
])
def test_separators(name, separators, expected):
    assert group_parts(name, NamingRules(separators=separators)) == expected


def test_camel_case_splitting():
    assert split_camel_case("heroRunAttack") == ["hero", "Run", "Attack"]
    assert split_camel_case("UIPanelBig") == ["UI", "Panel", "Big"]
    assert split_camel_case("Idle2") == ["Idle", "2"]
    assert split_camel_case("героїБіг") == ["герої", "Біг"]
    rules = NamingRules(separators="", split_camel_case=True)
    assert group_parts("heroRunAttack01.png", rules) == ["hero", "Run", "Attack"]
    assert group_parts("Logo.png", rules) == [OTHER_GROUP]
    both = NamingRules(separators="_", split_camel_case=True)
    assert split_name("spr_heroRun_01.png", both) == ["spr", "hero", "Run", "01"]


def test_max_depth():
    name = "spr_hero_idle_front.png"
    assert group_parts(name) == ["spr", "hero", "idle", "front"]
    assert group_parts(name, NamingRules(max_depth=2)) == ["spr", "hero"]
    assert group_parts(name, NamingRules(max_depth=1)) == ["spr"]


def test_stop_words_are_configurable_and_case_insensitive():
    assert group_parts("spr_hero_loop_xyz.png", NamingRules(stop_words=[])) == ["spr", "hero", "loop", "xyz"]
    assert group_parts("spr_hero_Shadow_x.png", NamingRules(stop_words=[" shadow "])) == ["spr", "hero"]


def test_stop_at_number_can_be_turned_off():
    rules = NamingRules(stop_at_number=False, short_part_length=0)
    assert group_parts("spr_hero_01_idle.png", rules) == ["spr", "hero", "01", "idle"]


def test_short_part_rule():
    assert group_parts("spr_hero_ok.png") == ["spr", "hero"]
    assert group_parts("spr_hero_ok.png", NamingRules(short_part_length=0)) == ["spr", "hero", "ok"]
    assert group_parts("spr_ab.png", NamingRules(short_part_from_level=2)) == ["spr"]
    assert group_parts("spr_hero_abc.png", NamingRules(short_part_length=3)) == ["spr", "hero"]


def test_trim_modes():
    name = "spr_heroB_IdleA2.png"
    assert group_parts(name) == ["spr", "hero", "Idle"]
    assert group_parts(name, NamingRules(trim_suffix=TRIM_DIGITS)) == ["spr", "heroB", "IdleA"]
    assert group_parts(name, NamingRules(trim_suffix=TRIM_NONE)) == ["spr", "heroB", "IdleA2"]


def test_case_insensitive_groups():
    rules = NamingRules(case_insensitive=True)
    assert group_parts("SPR_Hero_Idle.png", rules) == group_parts("spr_hero_idle.png", rules) == ["spr", "hero", "idle"]


def test_rules_round_trip_and_tolerate_bad_data():
    rules = NamingRules(separators="-.", split_camel_case=True, max_depth=3, stop_words=["x"],
                        stop_at_number=False, short_part_length=1, short_part_from_level=2,
                        trim_suffix=TRIM_DIGITS, case_insensitive=True)
    assert NamingRules.from_dict(rules.to_dict()) == rules
    assert NamingRules.from_dict(None) == DEFAULT_RULES
    assert NamingRules.from_dict({"max_depth": -1, "trim_suffix": "odd", "stop_words": "loop",
                                  "split_camel_case": 1, "unknown": True}) == DEFAULT_RULES
    assert NamingRules.from_dict({"separators": ""}).join_separator == ""
