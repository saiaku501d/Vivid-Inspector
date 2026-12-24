import json
import logging
import os
import threading
from pathlib import Path
from typing import Dict, List, Optional, Union

logger = logging.getLogger(__name__)


class HashCache:
    """
    Remembers file hashes between runs, keyed by the file's path and checked
    against its size and modification time, so unchanged files are not read again.

    Entries are kept in least-recently-used order; the oldest are dropped once
    there are more than MAX_ENTRIES.
    """

    VERSION = 1
    MAX_ENTRIES = 300_000

    def __init__(self, path: Union[str, Path]):
        self.path = Path(path)
        self._entries: Dict[str, List] = {}  # key -> [size, mtime_ns, hash]
        self._dirty = False
        self._lock = threading.Lock()
        self._load()

    def __len__(self) -> int:
        return len(self._entries)

    @staticmethod
    def _key(path: Union[str, Path]) -> str:
        return os.path.normcase(os.path.abspath(str(path)))

    def get(self, path: Union[str, Path], size: int, mtime_ns: int) -> Optional[str]:
        """The stored hash, if the file still has the size and modification time it had."""
        key = self._key(path)
        with self._lock:
            entry = self._entries.get(key)
            if entry is None or entry[0] != size or entry[1] != mtime_ns:
                return None
            self._entries[key] = self._entries.pop(key)  # most recently used goes last
            self._dirty = True
            return entry[2]

    def put(self, path: Union[str, Path], size: int, mtime_ns: int, file_hash: str) -> None:
        key = self._key(path)
        with self._lock:
            self._entries.pop(key, None)
            self._entries[key] = [size, mtime_ns, file_hash]
            while len(self._entries) > self.MAX_ENTRIES:
                del self._entries[next(iter(self._entries))]
            self._dirty = True

    def save(self) -> None:
        """Writes the cache if it changed; a failure is logged, not raised."""
        with self._lock:
            if not self._dirty:
                return
            data = {"version": self.VERSION, "entries": self._entries}
            tmp = self.path.with_name(self.path.name + ".tmp")
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
                os.replace(tmp, self.path)
                self._dirty = False
            except OSError as e:
                logger.warning(f"Could not save the hash cache to {self.path}: {e}")

    def _load(self) -> None:
        try:
            with open(self.path, "r", encoding="utf-8") as f:
                data = json.load(f)
        except FileNotFoundError:
            return
        except (OSError, ValueError) as e:
            logger.warning(f"Ignoring an unreadable hash cache {self.path}: {e}")
            return
        if not isinstance(data, dict) or data.get("version") != self.VERSION:
            return
        entries = data.get("entries")
        if not isinstance(entries, dict):
            return
        for key, entry in entries.items():
            if (isinstance(entry, list) and len(entry) == 3 and isinstance(entry[0], int)
                    and isinstance(entry[1], int) and isinstance(entry[2], str)):
                self._entries[key] = entry
