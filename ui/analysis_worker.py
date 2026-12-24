import logging
import time
from typing import Optional

from PyQt6.QtCore import QThread, pyqtSignal

from core.analyzer import AnalysisCancelled, AnalysisResult, AssetAnalyzer
from core.hash_cache import HashCache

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

    def __init__(self, base_path: str, compare_path: Optional[str], parent=None,
                 detect_renames: bool = True, hash_cache: Optional[HashCache] = None,
                 hash_cache_path: Optional[str] = None):
        """
        Args:
            detect_renames: Passed to the analyzer.
            hash_cache: The hash cache to use; if None and hash_cache_path is given,
                        it is loaded from there in the thread. Either way it is
                        available as the hash_cache attribute and saved after the run.
        """
        super().__init__(parent)
        self._base_path = base_path
        self._compare_path = compare_path
        self._detect_renames = detect_renames
        self._hash_cache_path = hash_cache_path
        self.hash_cache = hash_cache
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
            if self.hash_cache is None and self._hash_cache_path and self._detect_renames and self._compare_path:
                self.hash_cache = HashCache(self._hash_cache_path)
            self.result = AssetAnalyzer.analyze(
                self._base_path,
                self._compare_path,
                progress=self._report,
                should_cancel=lambda: self._cancel_requested,
                detect_renames=self._detect_renames,
                hash_cache=self.hash_cache,
            )
        except AnalysisCancelled:
            self.cancelled = True
        except Exception as e:
            logger.exception("Analysis failed")
            self.error = str(e) or type(e).__name__
        if self.hash_cache is not None:
            self.hash_cache.save()  # also after a cancel: the hashes read so far stay useful

    def _report(self, stage: str, done: int, total: int) -> None:
        now = time.monotonic()
        if (total and done == total) or now - self._last_report >= self.PROGRESS_INTERVAL:
            self._last_report = now
            self.progress.emit(stage, done, total)
