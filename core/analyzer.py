import logging
import os
from collections import Counter, defaultdict
from pathlib import Path
from typing import Callable, Dict, List, Optional, Set, Tuple
from dataclasses import dataclass, field

from .file_utils import file_name, get_file_hash

logger = logging.getLogger(__name__)

# Progress stages reported to the progress callback
STAGE_SCAN = "scan"  # listing folders: done = files found so far, total = 0 (unknown)
STAGE_HASH = "hash"  # comparing contents: done and total count files to hash

ProgressCallback = Callable[[str, int, int], None]


class AnalysisCancelled(Exception):
    """Raised when the analysis is stopped by its should_cancel callback."""


@dataclass
class AnalysisResult:
    """
    Data transfer object containing the results of a directory comparison.

    Files are identified by keys: the file name when it is unique within its
    directory tree, or the path relative to that tree (with "/" separators)
    when several files share the name.
    """
    is_single_mode: bool = False
    files_old_map: Dict[str, Path] = field(default_factory=dict)
    files_new_map: Dict[str, Path] = field(default_factory=dict)
    common_files: Set[str] = field(default_factory=set)
    deleted_files: Set[str] = field(default_factory=set)
    added_files: Set[str] = field(default_factory=set)
    renamed_files: Dict[str, str] = field(default_factory=dict)


def scan_files(
    root: Path,
    on_file: Callable[[int], None] = lambda found: None,
) -> Tuple[Dict[str, Path], Dict[str, int]]:
    """
    Lists every file under root with os.scandir, which reads the file type and,
    on Windows, the size from the folder listing without asking the disk about
    each file. Symbolic links to folders are not followed.

    Args:
        root: The folder to scan.
        on_file: Called with the number of files found so far, after each file.

    Returns:
        Tuple of two dicts keyed by file key (see AnalysisResult):
        key -> path, and key -> size in bytes.
    """
    entries: List[Tuple[str, Path, int]] = []
    folders: List[Tuple[str, str]] = [(str(root), "")]  # (folder path, its relative prefix)
    while folders:
        folder, prefix = folders.pop()
        try:
            with os.scandir(folder) as listing:
                for entry in listing:
                    try:
                        if entry.is_dir(follow_symlinks=False):
                            folders.append((entry.path, prefix + entry.name + "/"))
                        elif entry.is_file():
                            entries.append((prefix + entry.name, Path(entry.path), entry.stat().st_size))
                            on_file(len(entries))
                    except OSError as e:
                        logger.warning(f"Skipping {entry.path}: {e}")
        except OSError as e:
            logger.warning(f"Cannot read folder {folder}: {e}")

    entries.sort(key=lambda e: e[0])
    name_counts = Counter(file_name(rel) for rel, _, _ in entries)
    paths: Dict[str, Path] = {}
    sizes: Dict[str, int] = {}
    for rel, path, size in entries:
        name = file_name(rel)
        key = name if name_counts[name] == 1 else rel
        paths[key] = path
        sizes[key] = size
    return paths, sizes


class AssetAnalyzer:
    """
    Core engine for comparing two directories to detect added,
    deleted, common, and renamed files based on names and MD5 hashes.
    """

    @staticmethod
    def analyze(
        base_path: str,
        compare_path: Optional[str] = None,
        progress: Optional[ProgressCallback] = None,
        should_cancel: Optional[Callable[[], bool]] = None,
    ) -> AnalysisResult:
        """
        Scans and compares files between a base directory and an optional comparison directory.

        Args:
            base_path (str): The path to the base (old) directory.
            compare_path (Optional[str]): The path to the new directory. If None or equal
                                          to base_path, analysis runs in single mode.
            progress: Optional callback (stage, done, total); see STAGE_SCAN and STAGE_HASH.
            should_cancel: Optional callback; when it returns True the analysis
                           stops by raising AnalysisCancelled.

        Returns:
            AnalysisResult: An object containing categorized files and path mappings.
        """
        report = progress or (lambda stage, done, total: None)

        def check_cancel() -> None:
            if should_cancel and should_cancel():
                raise AnalysisCancelled()

        found_before = 0

        def on_file(found: int) -> None:
            check_cancel()
            report(STAGE_SCAN, found_before + found, 0)

        result = AnalysisResult()

        p_old = Path(base_path)
        if not p_old.exists() or not p_old.is_dir():
            logger.error(f"Base path does not exist or is not a directory: {base_path}")
            return result

        # Map base directory files
        result.files_old_map, old_sizes = scan_files(p_old, on_file)
        files_old = set(result.files_old_map.keys())

        # Determine mode
        if not compare_path or base_path == compare_path:
            result.is_single_mode = True
            result.files_new_map = result.files_old_map
            result.common_files = files_old
            return result

        p_new = Path(compare_path)
        if not p_new.exists() or not p_new.is_dir():
            logger.error(f"Comparison path does not exist or is not a directory: {compare_path}")
            return result

        # Map comparison directory files
        found_before = len(files_old)
        result.files_new_map, new_sizes = scan_files(p_new, on_file)
        files_new = set(result.files_new_map.keys())

        # Same key on both sides
        result.common_files = files_old & files_new

        # Same file name in another folder still counts as the same file
        old_by_name: Dict[str, List[str]] = defaultdict(list)
        for key in sorted(files_old - files_new):
            old_by_name[file_name(key)].append(key)

        raw_added: List[str] = []
        for key in sorted(files_new - files_old):
            candidates = old_by_name.get(file_name(key))
            if candidates:
                candidates.pop(0)
                result.common_files.add(key)
            else:
                raw_added.append(key)
        raw_deleted = sorted(key for keys in old_by_name.values() for key in keys)

        # Detect renames via MD5 hashing. Files of different sizes cannot have the
        # same content, so only files whose size occurs on both sides are read.
        shared_sizes = {old_sizes[k] for k in raw_deleted} & {new_sizes[k] for k in raw_added}
        del_to_hash = [k for k in raw_deleted if old_sizes[k] in shared_sizes]
        add_to_hash = [k for k in raw_added if new_sizes[k] in shared_sizes]
        result.deleted_files.update(k for k in raw_deleted if old_sizes[k] not in shared_sizes)
        result.added_files.update(k for k in raw_added if new_sizes[k] not in shared_sizes)

        total = len(del_to_hash) + len(add_to_hash)
        done = 0

        # Several deleted files may share content
        hash_del: Dict[Tuple[int, str], List[str]] = defaultdict(list)
        for key in del_to_hash:
            check_cancel()
            h = get_file_hash(str(result.files_old_map[key]))
            if h:
                hash_del[(old_sizes[key], h)].append(key)
            else:
                result.deleted_files.add(key)
            done += 1
            report(STAGE_HASH, done, total)

        for key in add_to_hash:
            check_cancel()
            h = get_file_hash(str(result.files_new_map[key]))
            candidates = hash_del.get((new_sizes[key], h)) if h else None
            if candidates:
                result.renamed_files[key] = candidates.pop(0)
            else:
                result.added_files.add(key)
            done += 1
            report(STAGE_HASH, done, total)

        for keys in hash_del.values():
            result.deleted_files.update(keys)
        return result
