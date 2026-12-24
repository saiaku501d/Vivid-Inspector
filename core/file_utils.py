import os
import hashlib
from typing import List, Optional

# Tree group for files whose names have no "_"-separated prefix
OTHER_GROUP = "Інше"

def get_file_hash(filepath: str) -> Optional[str]:
    """
    Calculates the MD5 hash of a file in chunks to minimize memory usage.

    Args:
        filepath (str): The absolute or relative path to the file.

    Returns:
        Optional[str]: The hex digest of the file's MD5 hash, or None if an error occurs.
    """
    if not os.path.exists(filepath):
        return None
        
    hasher = hashlib.md5()
    try:
        with open(filepath, 'rb') as f:
            for chunk in iter(lambda: f.read(65536), b""):
                hasher.update(chunk)
        return hasher.hexdigest()
    except Exception:
        return None

def file_name(key: str) -> str:
    """
    Returns the bare file name of a file key, which may be a relative path
    with "/" separators.
    """
    return key.rsplit('/', 1)[-1]

def get_file_path_parts(filename: str) -> List[str]:
    """
    Splits a filename into the groups of the results tree with the default
    naming rules; see core.naming for configurable rules.

    Args:
        filename (str): The file key to parse; only its file name is used.

    Returns:
        List[str]: A list of logical path parts.
    """
    from .naming import group_parts  # core.naming imports this module
    return group_parts(filename)
