import re
from dataclasses import asdict, dataclass, field, fields
from typing import Any, Dict, List

from .file_utils import OTHER_GROUP, file_name

# How the end of each group part is trimmed, so variants fall into one group
TRIM_NONE = "none"            # IdleA2 stays IdleA2
TRIM_DIGITS = "digits"        # Idle2 -> Idle
TRIM_CAPS_DIGITS = "caps_digits"  # IdleA2 -> Idle, heroB -> hero
TRIM_MODES = (TRIM_NONE, TRIM_DIGITS, TRIM_CAPS_DIGITS)

DEFAULT_STOP_WORDS = ["old", "new", "blink", "alt", "intro", "loop"]


@dataclass
class NamingRules:
    """
    How file names are split into the groups of the results tree.

    The defaults reproduce the original behaviour: "_" separates parts, the
    first part is always a group, and grouping stops at a number, at a stop
    word, or at a part of up to 2 characters from the third level on.
    """
    separators: str = "_"                # every character is a separator
    split_camel_case: bool = False       # heroRunAttack -> hero / Run / Attack
    max_depth: int = 0                   # 0: no limit
    stop_words: List[str] = field(default_factory=lambda: list(DEFAULT_STOP_WORDS))
    stop_at_number: bool = True          # a part of digits only ends the grouping
    short_part_length: int = 2           # 0: off
    short_part_from_level: int = 3       # the short-part rule applies from this level on
    trim_suffix: str = TRIM_CAPS_DIGITS  # applies from the second level on
    case_insensitive: bool = False       # Hero and hero form one group (named in lower case)

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Any) -> "NamingRules":
        """Builds rules from saved settings; missing or invalid values keep their defaults."""
        rules = cls()
        if not isinstance(data, dict):
            return rules
        for f in fields(cls):
            if f.name not in data:
                continue
            value = data[f.name]
            default = getattr(rules, f.name)
            if isinstance(default, bool):
                ok = isinstance(value, bool)
            elif isinstance(default, int):
                ok = isinstance(value, int) and not isinstance(value, bool) and value >= 0
            elif isinstance(default, list):
                ok = isinstance(value, list) and all(isinstance(v, str) for v in value)
            else:
                ok = isinstance(value, str)
            if ok:
                setattr(rules, f.name, value)
        if rules.trim_suffix not in TRIM_MODES:
            rules.trim_suffix = TRIM_CAPS_DIGITS
        return rules

    @property
    def join_separator(self) -> str:
        """The separator used to join group names back into a name prefix."""
        return self.separators[:1]


DEFAULT_RULES = NamingRules()


def split_camel_case(word: str) -> List[str]:
    """
    Splits a word where the letter case or the kind of character changes:
    heroRunAttack -> hero, Run, Attack; UIPanel -> UI, Panel; Idle2 -> Idle, 2.
    """
    parts: List[str] = []
    current = ""
    for i, ch in enumerate(word):
        if current:
            prev = word[i - 1]
            following = word[i + 1] if i + 1 < len(word) else ""
            if (
                (prev.islower() and ch.isupper())
                or (prev.isupper() and ch.isupper() and following.islower())
                or (prev.isalnum() and ch.isalnum() and prev.isdigit() != ch.isdigit())
            ):
                parts.append(current)
                current = ""
        current += ch
    if current:
        parts.append(current)
    return parts


def split_name(key: str, rules: NamingRules = DEFAULT_RULES) -> List[str]:
    """Splits a file's name, without its extension, into parts by the rules' separators."""
    name = file_name(key).rsplit('.', 1)[0]
    if rules.separators:
        parts = re.split("[" + re.escape(rules.separators) + "]", name)
    else:
        parts = [name]
    parts = [p for p in parts if p]  # doubled separators make no empty groups
    if rules.split_camel_case:
        parts = [word for p in parts for word in split_camel_case(p)]
    return parts


def _trim(part: str, mode: str) -> str:
    end = len(part)
    if mode == TRIM_DIGITS:
        while end and part[end - 1].isdigit():
            end -= 1
    elif mode == TRIM_CAPS_DIGITS:
        while end and (part[end - 1].isupper() or part[end - 1].isdigit()):
            end -= 1
    return part[:end] or part  # a part made only of what is trimmed stays as it is


def group_parts(key: str, rules: NamingRules = DEFAULT_RULES) -> List[str]:
    """
    The groups a file belongs to, from the top level down. A name that does not
    split into at least two parts goes to the "Other" group.
    """
    parts = split_name(key, rules)
    if len(parts) < 2:
        return [OTHER_GROUP]

    stop_words = {w.strip().lower() for w in rules.stop_words if w.strip()}

    def norm(part: str) -> str:
        return part.lower() if rules.case_insensitive else part

    path = [norm(parts[0])]
    for part in parts[1:]:
        if rules.max_depth and len(path) >= rules.max_depth:
            break
        level = len(path) + 1
        if rules.stop_at_number and part.isdigit():
            break
        if (rules.short_part_length and len(part) <= rules.short_part_length
                and level >= rules.short_part_from_level):
            break
        if part.lower() in stop_words:
            break
        path.append(norm(_trim(part, rules.trim_suffix)))
    return path
