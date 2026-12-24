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


def test_only_files_with_a_matching_size_are_hashed(dirs, monkeypatch):
    old, new = dirs
    write(old, "gone_small.png", "1")
    write(old, "gone_same.png", "abcd")
    write(new, "added_big.png", "123456789")
    write(new, "renamed.png", "abcd")
    hashed = []
    import core.analyzer as analyzer
    real_hash = analyzer.get_file_hash
    monkeypatch.setattr(analyzer, "get_file_hash", lambda p: hashed.append(Path(p).name) or real_hash(p))

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert sorted(hashed) == ["gone_same.png", "renamed.png"]
    assert r.renamed_files == {"renamed.png": "gone_same.png"}
    assert r.deleted_files == {"gone_small.png"}
    assert r.added_files == {"added_big.png"}


def test_same_size_different_content_is_not_a_rename(dirs):
    old, new = dirs
    write(old, "a.png", "abcd")
    write(new, "b.png", "wxyz")

    r = AssetAnalyzer.analyze(str(old), str(new))

    assert r.renamed_files == {}
    assert r.deleted_files == {"a.png"} and r.added_files == {"b.png"}


def test_progress_reports_scan_and_hash(dirs):
    from core.analyzer import STAGE_HASH, STAGE_SCAN
    old, new = dirs
    write(old, "a.png", "same")
    write(old, "sub/b.png", "x")
    write(new, "c.png", "same")
    events = []

    AssetAnalyzer.analyze(str(old), str(new), progress=lambda *e: events.append(e))

    scans = [done for stage, done, total in events if stage == STAGE_SCAN]
    assert scans == [1, 2, 3]  # files found so far, across both folders
    assert [e for e in events if e[0] == STAGE_HASH] == [(STAGE_HASH, 1, 2), (STAGE_HASH, 2, 2)]


def test_cancel_stops_the_analysis(dirs):
    from core.analyzer import AnalysisCancelled
    old, new = dirs
    write(old, "a.png", "1")
    write(new, "b.png", "2")

    with pytest.raises(AnalysisCancelled):
        AssetAnalyzer.analyze(str(old), str(new), should_cancel=lambda: True)


def test_symlinked_folders_are_not_followed(dirs):
    old, new = dirs
    write(old, "real/a.png", "1")
    try:
        (old / "link").symlink_to(old / "real", target_is_directory=True)
    except OSError:
        pytest.skip("symlinks are not available")

    r = AssetAnalyzer.analyze(str(old))

    assert r.common_files == {"a.png"}


def test_renames_can_be_turned_off(dirs, monkeypatch):
    old, new = dirs
    write(old, "hero_old.png", "pixels")
    write(new, "hero_new.png", "pixels")
    import core.analyzer as analyzer
    monkeypatch.setattr(analyzer, "get_file_hash", lambda path: pytest.fail("no file should be read"))

    r = AssetAnalyzer.analyze(str(old), str(new), detect_renames=False)

    assert not r.detect_renames
    assert r.renamed_files == {}
    assert r.deleted_files == {"hero_old.png"}
    assert r.added_files == {"hero_new.png"}
    assert r.hashed_files == 0


def test_a_second_analysis_takes_hashes_from_the_cache(dirs, tmp_path, monkeypatch):
    import os
    import core.analyzer as analyzer
    from core.hash_cache import HashCache
    old, new = dirs
    write(old, "hero_old.png", "pixels")
    write(new, "hero_new.png", "pixels")
    write(old, "gone.png", "xxxxxx")  # same size, other content
    cache_file = tmp_path / "cache.json"
    reads = []
    real_hash = analyzer.get_file_hash
    monkeypatch.setattr(analyzer, "get_file_hash", lambda path: reads.append(path) or real_hash(path))

    def run():
        cache = HashCache(cache_file)
        result = AssetAnalyzer.analyze(str(old), str(new), hash_cache=cache)
        cache.save()
        return result

    first = run()
    assert (first.hashed_files, first.cached_hashes, len(reads)) == (3, 0, 3)

    reads.clear()
    second = run()
    assert reads == []
    assert (second.hashed_files, second.cached_hashes) == (3, 3)
    assert second.renamed_files == {"hero_new.png": "hero_old.png"}
    assert second.deleted_files == {"gone.png"}

    # A changed file (same size, newer modification time) is read again
    write(new, "hero_new.png", "pixelz")
    st = os.stat(new / "hero_new.png")
    os.utime(new / "hero_new.png", ns=(st.st_atime_ns, st.st_mtime_ns + 10_000_000))
    reads.clear()
    third = run()
    assert [Path(r).name for r in reads] == ["hero_new.png"]
    assert third.renamed_files == {}
