import json
import re
from pathlib import Path

LOCALES = Path(__file__).resolve().parent.parent / "locales"


def load(lang):
    return json.loads((LOCALES / f"{lang}.json").read_text(encoding="utf-8"))


def placeholders(text):
    return sorted(re.findall(r"\{[^{}]*\}", text))


def test_languages_have_the_same_keys_and_placeholders():
    en, uk = load("en"), load("uk")
    assert set(en) == set(uk)
    for key in en:
        assert placeholders(en[key]) == placeholders(uk[key]), key
