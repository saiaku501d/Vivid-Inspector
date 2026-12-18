from typing import Sequence

from .file_utils import file_name


def passes_filters(
    key: str,
    include: Sequence[str],
    exclude: Sequence[str],
    require_capital: bool,
) -> bool:
    """
    Checks a file against the text filters. Only the file name is checked,
    not the folders in its key.

    Args:
        key: The file key (a file name or a relative path).
        include: Lowercase substrings; if any are given, the name must contain one.
        exclude: Lowercase substrings; the name must contain none of them.
        require_capital: Whether the second "_"-separated part must start with a capital.

    Returns:
        bool: True if the file should be shown.
    """
    name = file_name(key)
    if require_capital:
        parts = name.split('_')
        if len(parts) < 2 or not parts[1] or not parts[1][0].isupper():
            return False
    lowered = name.lower()
    if exclude and any(exc in lowered for exc in exclude):
        return False
    if include and not any(inc in lowered for inc in include):
        return False
    return True
