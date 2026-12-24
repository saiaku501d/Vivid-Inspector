import logging
import time
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal

from core.analyzer import AnalysisCancelled, AnalysisResult, AssetAnalyzer

logger = logging.getLogger(__name__)


class AnalysisWorker(QThread):
    """
    Runs AssetAnalyzer.analyze in a background thread so the window stays responsive.

    When the thread finishes, exactly one of result, error or cancelled describes
    the outcome; connect to QThread.finished to read it.
    """

    # (stage, done, total) as reported by the analyzer, at most every PROGRESS_INTERVAL seconds
    progress = pyqtSignal(str, int, int)

    PROGRESS_INTERVAL = 0.05

    def __init__(self, base_path: str, compare_path: Optional[str], parent=None):
        super().__init__(parent)
        self._base_path = base_path
        self._compare_path = compare_path
        self._cancel_requested = False
        self._last_report = 0.0

        self.result: Optional[AnalysisResult] = None
        self.error: Optional[str] = None
        self.cancelled = False

    def cancel(self) -> None:
        """Asks the analysis to stop at the next file."""
        self._cancel_requested = True

    def run(self) -> None:
        try:
            self.result = AssetAnalyzer.analyze(
                self._base_path,
                self._compare_path,
                progress=self._report,
                should_cancel=lambda: self._cancel_requested,
            )
        except AnalysisCancelled:
            self.cancelled = True
        except Exception as e:
            logger.exception("Analysis failed")
            self.error = str(e) or type(e).__name__

    def _report(self, stage: str, done: int, total: int) -> None:
        now = time.monotonic()
        if (total and done == total) or now - self._last_report >= self.PROGRESS_INTERVAL:
            self._last_report = now
            self.progress.emit(stage, done, total)
