"""One application's folder of custom themes."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

from epy_export._ui import _theme, _theme_style, user_theme_catalogue
from epy_export._ui._theme_style import ThemeError, UserTheme
from epy_export._ui.user_theme_catalogue import (
    UserThemeCatalogue,
    config_root,
    merge_user_themes,
    safe_stem,
)

_COLOURS = {
    "surface": "#ffffff",
    "surface_alt": "#f3f3f3",
    "text": "#111111",
    "muted": "#666666",
    "border": "#cccccc",
    "primary": "#003366",
    "accent": "#cc6600",
    "danger": "#aa0000",
}


@pytest.fixture
def catalogue() -> UserThemeCatalogue:
    return UserThemeCatalogue(
        app_name="epy_test",
        layouts=lambda: ["corporate", "academic"],
    )


def _save(
    catalogue: UserThemeCatalogue, directory: Path, name: str = "Mine"
) -> str:
    return catalogue.save(
        directory,
        name,
        dict.fromkeys(_theme.PALETTE_KEYS, "#112233"),
        theme_id=None,
        document_layout="corporate",
        typography=None,
        callouts=None,
    )


def test_safe_stem_slugifies_and_never_returns_nothing() -> None:
    assert safe_stem("  My Theme! ") == "my-theme"
    assert safe_stem("***") == "custom-theme"


def test_the_folder_is_named_after_the_application() -> None:
    folder = UserThemeCatalogue("epy_test", lambda: []).directory()

    assert folder.parts[-2:] == ("epy_test", "themes")


def test_the_config_root_comes_from_qt_when_it_imports() -> None:
    assert config_root().is_absolute()


def test_without_qt_the_root_follows_the_operating_system(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", None)
    for platform, env, expected in (
        ("win32", {"APPDATA": str(tmp_path / "roaming")}, "roaming"),
        ("linux", {"XDG_CONFIG_HOME": str(tmp_path / "xdg")}, "xdg"),
    ):
        monkeypatch.setattr(sys, "platform", platform)
        for key in ("APPDATA", "XDG_CONFIG_HOME"):
            monkeypatch.delenv(key, raising=False)
        for key, value in env.items():
            monkeypatch.setenv(key, value)
        assert config_root().name == expected


def test_without_qt_or_environment_the_root_is_under_the_home(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", None)
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    for key in ("APPDATA", "XDG_CONFIG_HOME"):
        monkeypatch.delenv(key, raising=False)
    expected = {
        "win32": tmp_path / "AppData" / "Roaming",
        "darwin": tmp_path / "Library" / "Application Support",
        "linux": tmp_path / ".config",
    }
    for platform, root in expected.items():
        monkeypatch.setattr(sys, "platform", platform)
        assert config_root() == root


def test_a_saved_theme_is_read_back_and_deleted(
    catalogue: UserThemeCatalogue, tmp_path: Path
) -> None:
    theme_id = _save(catalogue, tmp_path / "themes")

    stored = catalogue.read_all(tmp_path / "themes")
    assert theme_id == "mine"
    assert stored["mine"].document_layout == "corporate"
    assert not list((tmp_path / "themes").glob("*.new.epyson"))

    catalogue.delete(tmp_path / "themes", "mine")
    catalogue.delete(tmp_path / "themes", "mine")
    assert catalogue.read_all(tmp_path / "themes") == {}


def test_a_blank_name_or_an_identity_id_is_refused(
    catalogue: UserThemeCatalogue, tmp_path: Path
) -> None:
    with pytest.raises(ThemeError, match="display name"):
        _save(catalogue, tmp_path, name="   ")
    with pytest.raises(ThemeError, match="'corporate'"):
        _save(catalogue, tmp_path, name="Corporate")
    assert not list(tmp_path.glob("*"))


def test_optional_blocks_are_written_when_given(
    catalogue: UserThemeCatalogue, tmp_path: Path
) -> None:
    typography = {
        "fonts": {"text": "Calibri", "code": "Consolas"},
        "scales": {
            role: {"size": 12.0, "weight": "400"}
            for role in _theme_style.SCALE_ROLES
        },
    }
    callouts = {
        kind: {"bg": "#ffffff", "border": "#000000"}
        for kind in _theme_style.CALLOUT_KINDS
    }

    catalogue.save(
        tmp_path,
        "Rich",
        dict.fromkeys(_theme.PALETTE_KEYS, "#112233"),
        theme_id="rich",
        document_layout="academic",
        typography=typography,
        callouts=callouts,
    )

    written = (tmp_path / "rich.epyson").read_text(encoding="utf-8")
    payload = json.loads(written)
    assert payload["typography"]["fonts"] == typography["fonts"]
    assert payload["callouts"] == callouts


def test_a_payload_the_door_refuses_leaves_nothing(
    catalogue: UserThemeCatalogue, tmp_path: Path
) -> None:
    with pytest.raises(ThemeError):
        catalogue.save(
            tmp_path,
            "Bad",
            {"surface": "not-a-colour"},
            theme_id=None,
            document_layout="corporate",
            typography=None,
            callouts=None,
        )

    assert not list(tmp_path.glob("*"))


def test_corrupt_staged_and_foreign_themes_are_skipped(
    catalogue: UserThemeCatalogue, tmp_path: Path
) -> None:
    _save(catalogue, tmp_path)
    (tmp_path / "corrupt.epyson").write_text("{", encoding="utf-8")
    (tmp_path / "half.new.epyson").write_text("{}", encoding="utf-8")
    foreign = UserThemeCatalogue("x", lambda: ["academic"])

    assert set(catalogue.read_all(tmp_path)) == {"mine"}
    assert foreign.read_all(tmp_path) == {}


def test_the_module_publishes_its_names() -> None:
    assert user_theme_catalogue.__all__ == [
        "UserThemeCatalogue",
        "config_root",
        "merge_user_themes",
        "safe_stem",
    ]


def test_each_custom_theme_is_built_on_its_identity() -> None:
    users = {
        "mine": UserTheme(
            "mine", "Mine", {}, "corporate", None, None
        )
    }

    merged = merge_user_themes(
        {"corporate": "C", "academic": "A"},
        users,
        lambda user, base: f"{user.id}<{base}",
    )

    assert merged == {"corporate": "C", "academic": "A", "mine": "mine<C"}

