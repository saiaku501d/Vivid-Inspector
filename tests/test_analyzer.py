from pathlib import Path

import pytest

from core.analyzer import AssetAnalyzer


def write(root: Path, rel: str, content: str) -> None:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(content, encoding="utf-8")


@pytest.fixture
def dirs(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    return old, new


def test_basic_categories(dirs):
    old, new = dirs
    write(old, "keep.png", "same")
    write(new, "keep.png", "changed content is still common")
    write(old, "gone.png", "gone")
    write(new, "fresh.png", "fresh")
    write(old, "hero_old.png", "pixels")
    write(new, "hero_new.png", "pixels")

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert not r.is_single_mode
    assert r.common_files == {"keep.png"}
    assert r.deleted_files == {"gone.png"}
    assert r.added_files == {"fresh.png"}
    assert r.renamed_files == {"hero_new.png": "hero_old.png"}


def test_deleted_files_with_identical_content_are_all_reported(dirs):
    old, new = dirs
    write(old, "a.png", "same")
    write(old, "b.png", "same")
    write(old, "c.png", "same")
    write(new, "renamed.png", "same")

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert len(r.renamed_files) == 1
    reported_old = set(r.renamed_files.values()) | r.deleted_files
    assert reported_old == {"a.png", "b.png", "c.png"}
    assert r.added_files == set()


def test_unreadable_deleted_file_is_still_deleted(dirs, monkeypatch):
    old, new = dirs
    write(old, "locked.png", "x")
    write(new, "other.png", "y")
    monkeypatch.setattr("core.analyzer.get_file_hash", lambda path: None)

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert r.deleted_files == {"locked.png"}
    assert r.added_files == {"other.png"}


def test_same_name_in_different_folders_is_not_lost(dirs):
    old, new = dirs
    write(old, "dup.png", "root")
    write(old, "sub/dup.png", "nested")
    write(new, "dup.png", "root")
    write(new, "sub/dup.png", "nested")

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert set(r.files_old_map) == {"dup.png", "sub/dup.png"}
    assert r.common_files == {"dup.png", "sub/dup.png"}
    assert r.files_new_map["sub/dup.png"] == new / "sub" / "dup.png"


def test_unique_names_keep_plain_keys_even_when_nested(dirs):
    old, new = dirs
    write(old, "textures/hero_idle.png", "a")
    write(new, "sprites/hero_idle.png", "b")

    r = AssetAnalyzer.analyze(str(old), str(new))

    # A unique file name is matched by name, whatever its folder, as before.
    assert r.common_files == {"hero_idle.png"}
    assert r.deleted_files == r.added_files == set()


def test_duplicate_name_on_one_side_still_matches_by_name(dirs):
    old, new = dirs
    write(old, "a/x.png", "1")
    write(old, "b/x.png", "2")
    write(new, "x.png", "3")

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert r.common_files == {"x.png"}
    assert r.deleted_files == {"b/x.png"}
    assert r.added_files == set()


def test_single_mode(dirs):
    old, _ = dirs
    write(old, "a.png", "1")
    write(old, "sub/a.png", "2")
    write(old, "b.png", "3")

    r = AssetAnalyzer.analyze(str(old))

    assert r.is_single_mode
    assert r.common_files == {"a.png", "sub/a.png", "b.png"}
    assert r.files_new_map is r.files_old_map


def test_missing_base_path_returns_empty_result(tmp_path):
    r = AssetAnalyzer.analyze(str(tmp_path / "missing"))
    assert r.common_files == set() and r.files_old_map == {}
