import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from PyQt6.QtWidgets import QApplication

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
