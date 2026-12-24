import pytest

from utils.config import edit_version, validate_version


@pytest.fixture
def profile(tmp_path):
    for name in ("v1", "v2", "moved"):
        (tmp_path / name).mkdir()
    return {
        "versions": {"v1": "/old/place/v1", "v2": str(tmp_path / "v2")},
        "last_v1": "v1",
        "last_v2": "v2",
    }, tmp_path


def test_validate_version(profile):
    prof, root = profile
    versions = prof["versions"]
    folder = str(root / "moved")
    assert validate_version(versions, "v1", "v1", folder) is None
    assert validate_version(versions, "v1", "  ", folder) == "err_v_name_empty"
    assert validate_version(versions, "v1", "v2", folder) == "err_v_name_taken"
    assert validate_version(versions, "v1", "v1", "/old/place/v1") == "err_v_path_missing"
    assert validate_version(versions, "v1", "v1", "") == "err_v_path_missing"


def test_change_path_only(profile):
    prof, root = profile
    edit_version(prof, "v1", "v1", str(root / "moved"))
    assert prof["versions"]["v1"] == str(root / "moved")
    assert prof["last_v1"] == "v1"


def test_rename_keeps_order_and_selection(profile):
    prof, root = profile
    edit_version(prof, "v1", " release ", str(root / "v1"))
    assert list(prof["versions"]) == ["release", "v2"]
    assert prof["versions"]["release"] == str(root / "v1")
    assert prof["last_v1"] == "release"
    assert prof["last_v2"] == "v2"


def test_rename_updates_comparison_selection(profile):
    prof, root = profile
    edit_version(prof, "v2", "patch", str(root / "v2"))
    assert prof["last_v2"] == "patch"


def test_invalid_edit_changes_nothing(profile):
    prof, root = profile
    before = {k: (dict(v) if isinstance(v, dict) else v) for k, v in prof.items()}
    with pytest.raises(ValueError):
        edit_version(prof, "v1", "v2", str(root / "moved"))
    with pytest.raises(KeyError):
        edit_version(prof, "missing", "x", str(root / "moved"))
    assert prof == before
