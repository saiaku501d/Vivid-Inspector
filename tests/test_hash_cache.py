import json

from core.hash_cache import HashCache


def test_hashes_survive_a_restart(tmp_path):
    cache_file = tmp_path / "hash_cache.json"
    cache = HashCache(cache_file)
    cache.put(tmp_path / "a.png", 10, 111, "abc")
    cache.save()

    again = HashCache(cache_file)
    assert again.get(tmp_path / "a.png", 10, 111) == "abc"


def test_a_changed_file_is_not_served_from_the_cache(tmp_path):
    cache = HashCache(tmp_path / "c.json")
    cache.put(tmp_path / "a.png", 10, 111, "abc")
    assert cache.get(tmp_path / "a.png", 11, 111) is None  # other size
    assert cache.get(tmp_path / "a.png", 10, 222) is None  # other modification time
    assert cache.get(tmp_path / "b.png", 10, 111) is None


def test_the_least_recently_used_entries_are_dropped(tmp_path, monkeypatch):
    monkeypatch.setattr(HashCache, "MAX_ENTRIES", 2)
    cache = HashCache(tmp_path / "c.json")
    cache.put("a", 1, 1, "ha")
    cache.put("b", 1, 1, "hb")
    assert cache.get("a", 1, 1) == "ha"  # a is now the most recently used
    cache.put("c", 1, 1, "hc")
    assert len(cache) == 2
    assert cache.get("b", 1, 1) is None
    assert cache.get("a", 1, 1) == "ha"


def test_a_broken_or_foreign_cache_file_is_ignored(tmp_path):
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    assert len(HashCache(bad)) == 0

    old = tmp_path / "old.json"
    old.write_text(json.dumps({"version": 0, "entries": {"x": [1, 1, "h"]}}), encoding="utf-8")
    assert len(HashCache(old)) == 0

    mixed = tmp_path / "mixed.json"
    mixed.write_text(json.dumps({"version": HashCache.VERSION,
                                 "entries": {"ok": [1, 2, "h"], "bad": [1, "2", "h"], "short": [1]}}),
                     encoding="utf-8")
    assert len(HashCache(mixed)) == 1


def test_save_failure_is_not_raised(tmp_path):
    cache = HashCache(tmp_path / "missing_folder" / "c.json")
    cache.put("a", 1, 1, "h")
    cache.save()  # logs a warning only
