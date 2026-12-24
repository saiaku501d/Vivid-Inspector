import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PySide6.QtWidgets import QApplication

from ui.analysis_worker import AnalysisWorker


@pytest.fixture(scope="module")
def app():
    return QApplication.instance() or QApplication([])


def make_tree(tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "a.png").write_text("same")
    (new / "b.png").write_text("same")
    return str(old), str(new)


def test_worker_returns_the_result(app, tmp_path):
    old, new = make_tree(tmp_path)
    worker = AnalysisWorker(old, new)
    worker.start()
    assert worker.wait(10_000)

    assert worker.error is None and not worker.cancelled
    assert worker.result.renamed_files == {"b.png": "a.png"}


def test_worker_can_be_cancelled(app, tmp_path):
    old, new = make_tree(tmp_path)
    worker = AnalysisWorker(old, new)
    worker.cancel()
    worker.start()
    assert worker.wait(10_000)

    assert worker.cancelled and worker.result is None and worker.error is None


def test_worker_reports_errors(app, tmp_path, monkeypatch):
    old, new = make_tree(tmp_path)

    def broken(*args, **kwargs):
        raise RuntimeError("disk on fire")

    monkeypatch.setattr("ui.analysis_worker.AssetAnalyzer.analyze", broken)
    worker = AnalysisWorker(old, new)
    worker.start()
    assert worker.wait(10_000)

    assert worker.error == "disk on fire" and worker.result is None


def test_worker_loads_and_saves_the_hash_cache(app, tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    (old / "a_old.png").write_text("same")
    (new / "a_new.png").write_text("same")
    cache_file = tmp_path / "hash_cache.json"

    worker = AnalysisWorker(str(old), str(new), hash_cache_path=str(cache_file))
    worker.start()
    worker.wait()

    assert worker.result.renamed_files == {"a_new.png": "a_old.png"}
    assert len(worker.hash_cache) == 2
    assert cache_file.exists()

    again = AnalysisWorker(str(old), str(new), hash_cache=worker.hash_cache)
    again.start()
    again.wait()
    assert again.result.cached_hashes == 2


def test_worker_without_rename_search_needs_no_cache(app, tmp_path):
    old, new = tmp_path / "old", tmp_path / "new"
    old.mkdir()
    new.mkdir()
    worker = AnalysisWorker(str(old), str(new), detect_renames=False,
                            hash_cache_path=str(tmp_path / "hash_cache.json"))
    worker.start()
    worker.wait()
    assert worker.hash_cache is None
    assert not (tmp_path / "hash_cache.json").exists()
