from core.file_utils import file_name, get_file_hash, get_file_path_parts


def test_file_name_strips_folders():
    assert file_name("hero_idle.png") == "hero_idle.png"
    assert file_name("sub/dir/hero_idle.png") == "hero_idle.png"


def test_path_parts_group_by_prefix():
    assert get_file_path_parts("hero_idle_01.png") == ["hero", "idle"]
    assert get_file_path_parts("ui_ButtonA_old.png") == ["ui", "Button"]


def test_path_parts_without_delimiter_go_to_other():
    assert get_file_path_parts("logo.png") == ["Інше"]


def test_path_parts_ignore_folders_in_key():
    assert get_file_path_parts("sub/hero_idle.png") == get_file_path_parts("hero_idle.png")


def test_file_hash(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    a.write_bytes(b"data")
    b.write_bytes(b"data")
    assert get_file_hash(str(a)) == get_file_hash(str(b)) is not None
    assert get_file_hash(str(tmp_path / "missing")) is None
