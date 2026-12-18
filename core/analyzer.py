import logging
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Set, Optional
from dataclasses import dataclass, field

from .file_utils import file_name, get_file_hash

logger = logging.getLogger(__name__)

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

def index_files(root: Path) -> Dict[str, Path]:
    """
    Maps every file under root to its key: the bare file name if no other file
    in the tree has that name, otherwise its relative path.
    """
    files = sorted(
        (f for f in root.rglob('*') if f.is_file()),
        key=lambda f: f.relative_to(root).as_posix(),
    )
    name_counts = Counter(f.name for f in files)
    return {
        f.name if name_counts[f.name] == 1 else f.relative_to(root).as_posix(): f
        for f in files
    }


class AssetAnalyzer:
    """
    Core engine for comparing two directories to detect added, 
    deleted, common, and renamed files based on names and MD5 hashes.
    """

    @staticmethod
    def analyze(base_path: str, compare_path: Optional[str] = None) -> AnalysisResult:
        """
        Scans and compares files between a base directory and an optional comparison directory.

        Args:
            base_path (str): The path to the base (old) directory.
            compare_path (Optional[str]): The path to the new directory. If None or equal 
                                          to base_path, analysis runs in single mode.

        Returns:
            AnalysisResult: An object containing categorized files and path mappings.
        """
        result = AnalysisResult()
        
        p_old = Path(base_path)
        if not p_old.exists() or not p_old.is_dir():
            logger.error(f"Base path does not exist or is not a directory: {base_path}")
            return result

        # Map base directory files
        result.files_old_map = index_files(p_old)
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
        result.files_new_map = index_files(p_new)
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
        raw_deleted = [key for keys in old_by_name.values() for key in keys]

        # Detect renames via MD5 hashing; several deleted files may share content
        hash_del: Dict[str, List[str]] = defaultdict(list)
        for key in sorted(raw_deleted):
            h = get_file_hash(str(result.files_old_map[key]))
            if h:
                hash_del[h].append(key)
            else:
                result.deleted_files.add(key)

        for key in raw_added:
            h = get_file_hash(str(result.files_new_map[key]))
            if h and hash_del.get(h):
                result.renamed_files[key] = hash_del[h].pop(0)
            else:
                result.added_files.add(key)

        for keys in hash_del.values():
            result.deleted_files.update(keys)
        return result
