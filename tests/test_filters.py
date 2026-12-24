from core.filters import passes_filters


def test_no_filters_pass_everything():
    assert passes_filters("anything.png", [], [], False)


def test_include_and_exclude_are_case_insensitive_substrings():
    assert passes_filters("Hero_Idle.png", ["hero"], [], False)
    assert not passes_filters("Hero_Idle.png", ["enemy"], [], False)
    assert not passes_filters("Hero_Idle.png", [], ["idle"], False)


def test_exclude_wins_over_include():
    assert not passes_filters("hero_idle.png", ["hero"], ["idle"], False)


def test_capital_second_part():
    assert passes_filters("ui_Button.png", [], [], True)
    assert not passes_filters("ui_button.png", [], [], True)
    assert not passes_filters("logo.png", [], [], True)


def test_filters_look_at_file_name_not_folder():
    assert not passes_filters("hero/enemy_idle.png", ["hero"], [], False)
    assert passes_filters("sub_dir/ui_Button.png", [], [], True)


def test_capital_second_part_follows_the_naming_rules():
    from core.naming import NamingRules
    assert passes_filters("ui-Button.png", [], [], True, NamingRules(separators="-"))
    assert not passes_filters("ui-Button.png", [], [], True)
    assert passes_filters("uiButton.png", [], [], True, NamingRules(separators="", split_camel_case=True))
