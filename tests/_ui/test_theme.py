"""The shared theme: palettes and the stylesheet built from them."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from epy_export._core._styles._door import list_layout_ids
from epy_export._ui import _theme


class _App:
    """A stand-in for ``QApplication`` that records the stylesheet."""

    def __init__(self) -> None:
        self.sheet = ""
        self.calls = 0

    def setStyleSheet(self, sheet: str) -> None:  # noqa: N802 - Qt spelling
        self.sheet = sheet
        self.calls += 1

    def styleSheet(self) -> str:  # noqa: N802 - Qt spelling
        return self.sheet or ""


def test_names_are_the_standard_layouts() -> None:
    assert _theme.bundled_names() == [
        "corporate",
        "academic",
        "classic",
        "minimal",
        "technical",
        "craft",
        "handwritten",
        "creative",
        "professional",
        "scientific",
        "craft_dark",
    ]


def test_every_palette_is_complete() -> None:
    for name in _theme.names():
        table = _theme.palette(name)
        assert set(table) == {
            "primary",
            "accent",
            "surface",
            "surface_alt",
            "text",
            "muted",
            "border",
            "on_primary",
        }


def test_an_unknown_theme_falls_back() -> None:
    assert _theme.palette("nope") == _theme.palette(_theme.DEFAULT_THEME)


def test_qss_carries_the_palette_and_the_widgets() -> None:
    sheet = _theme.qss("technical")
    assert _theme.PALETTES["technical"]["accent"] in sheet
    assert "QPushButton" in sheet
    assert "QLineEdit" in sheet


def test_apply_sets_the_stylesheet() -> None:
    app = _App()
    _theme.apply(app)
    assert app.sheet == _theme.qss(_theme.DEFAULT_THEME)


def test_apply_without_an_application_is_a_no_op() -> None:
    _theme.apply(None)


def test_apply_chrome_appends_and_replaces_the_block() -> None:
    app = _App()
    app.setStyleSheet("document theme")
    _theme.apply_chrome(app, "craft")
    first = app.sheet
    assert "document theme" in first
    assert "ePy craft chrome" in first
    _theme.apply_chrome(app, "craft_dark")
    assert app.sheet.count("ePy craft chrome") == 1
    assert "document theme" in app.sheet
    _theme.apply_chrome(None)


def test_applying_the_same_chrome_twice_does_not_rewrite_it() -> None:
    """Re-applying the same chrome is a no-op: Qt parses the whole sheet."""
    app = _App()
    app.setStyleSheet("document theme")
    app.calls = 0

    _theme.apply_chrome(app, "craft")
    assert app.calls == 1

    _theme.apply_chrome(app, "craft")
    assert app.calls == 1

    _theme.apply_chrome(app, "craft_dark")
    assert app.calls == 2


def test_a_document_theme_invalidates_the_chrome_cache() -> None:
    """A new document sheet must get the chrome appended again."""
    app = _App()
    app.setStyleSheet("document theme")
    _theme.apply_chrome(app, "craft")
    app.calls = 0

    _theme.apply(app, "classic")
    _theme.apply_chrome(app, "craft")

    assert app.calls == 2


def test_a_user_theme_round_trips(tmp_path, monkeypatch) -> None:
    """A custom palette is saved, offered, applied and deleted."""
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    _theme.reload_user_themes()
    colors = dict(_theme.palette("craft"))
    colors["accent"] = "#123456"
    theme_id = _theme.save_user_theme("My custom theme", colors)
    assert theme_id in _theme.names()
    assert _theme.display_name(theme_id) == "My custom theme"
    assert _theme.palette(theme_id)["accent"] == "#123456"
    assert "#123456" in _theme.qss(theme_id)
    _theme.delete_user_theme(theme_id)
    assert theme_id not in _theme.names()


def test_each_app_owns_its_theme_catalogue(tmp_path, monkeypatch) -> None:
    """A theme created in one app is invisible in another."""
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    try:
        _theme.use_namespace("app_one")
        _theme.save_user_theme("Only here", dict(_theme.palette("craft")))
        _theme.use_namespace("app_two")
        assert "only-here" not in _theme.names()
        _theme.use_namespace("app_one")
        assert "only-here" in _theme.names()
        assert _theme.document_layout("only-here") == "corporate"
    finally:
        _theme.use_namespace("")
        _theme.reload_user_themes()


def test_namespace_reports_the_catalogue_in_force(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    try:
        _theme.use_namespace("chosen")
        assert _theme.namespace() == "chosen"
    finally:
        _theme.use_namespace("")
        _theme.reload_user_themes()


def test_a_bad_colour_is_refused() -> None:
    colors = dict(_theme.palette("craft"))
    colors["primary"] = "blue"
    with pytest.raises(ValueError, match="invalid colour"):
        _theme.validate_palette(colors)


def test_malformed_user_theme_files_are_ignored(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """A broken, non-object, wrongly-coloured or unreadable file is skipped."""
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    (tmp_path / "broken.json").write_text("{", encoding="utf-8")
    (tmp_path / "not-an-object.json").write_text(
        '{"palette": []}', encoding="utf-8"
    )
    invalid = dict(_theme.palette("craft"))
    invalid["accent"] = "nope"
    (tmp_path / "invalid.json").write_text(
        json.dumps({"palette": invalid}), encoding="utf-8"
    )
    (tmp_path / "folder.json").mkdir()
    try:
        assert _theme.reload_user_themes() == {}
    finally:
        _theme.reload_user_themes()


def test_document_layout_follows_a_theme_and_its_custom_layout(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    try:
        _theme.use_namespace("")
        assert _theme.document_layout("technical") == "technical"
        theme_id = _theme.save_user_theme(
            "Custom layout",
            dict(_theme.palette("craft")),
            document_layout="academic",
        )
        assert _theme.document_layout(theme_id) == "academic"
    finally:
        _theme.use_namespace("")
        _theme.reload_user_themes()


CHROME_ONLY = ("craft", "craft_dark")


def test_an_unknown_name_is_refused_by_name_and_never_becomes_corporate() -> (
    None
):
    with pytest.raises(ValueError) as raised:
        _theme.document_layout("unknown")

    message = str(raised.value)
    assert "'unknown' is neither a theme nor a layout" in message
    assert "corporate" in message
    assert "quotation" not in message


def test_a_retired_layout_is_refused_naming_the_theme_that_carries_it(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    try:
        _theme.use_namespace("")
        theme_id = _theme.save_user_theme(
            "Old quotation",
            dict(_theme.palette("craft")),
            document_layout="quotation",
        )

        with pytest.raises(ValueError) as raised:
            _theme.document_layout(theme_id)

        message = str(raised.value)
        assert f"theme {theme_id!r}" in message
        assert "'quotation'" in message
        assert "does not publish" in message
    finally:
        _theme.use_namespace("")
        _theme.reload_user_themes()


@pytest.mark.parametrize("name", CHROME_ONLY)
def test_a_chrome_only_palette_carries_no_layout(name: str) -> None:
    assert name in _theme.PALETTES
    assert name not in list_layout_ids()
    assert _theme.document_layout(name) == ""


def test_every_other_bundled_palette_is_named_after_a_published_layout() -> (
    None
):
    others = [n for n in _theme.bundled_names() if n not in CHROME_ONLY]

    assert others
    assert sorted(others) == sorted(list_layout_ids())
    for name in others:
        assert _theme.document_layout(name) == name


def test_a_custom_theme_is_identified_and_listed(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    try:
        _theme.use_namespace("")
        theme_id = _theme.save_user_theme(
            "Custom one", dict(_theme.palette("craft"))
        )
        assert _theme.is_user_theme(theme_id)
        assert not _theme.is_user_theme("craft")
        assert theme_id in _theme.user_theme_ids()
    finally:
        _theme.use_namespace("")
        _theme.reload_user_themes()


def test_saving_a_theme_needs_a_name_and_avoids_bundled_ids(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    colors = dict(_theme.palette("craft"))
    with pytest.raises(ValueError, match="display name"):
        _theme.save_user_theme("   ", colors)
    with pytest.raises(ValueError, match="built-in"):
        _theme.save_user_theme("Corporate", colors)


def test_a_bundled_theme_cannot_be_deleted() -> None:
    with pytest.raises(ValueError, match="built-in"):
        _theme.delete_user_theme("craft")


@pytest.mark.parametrize("name", _theme.bundled_names())
def test_every_bundled_theme_paints_its_whole_palette(name: str) -> None:
    sheet = _theme.qss(name)

    for colour in _theme.PALETTES[name].values():
        assert colour in sheet
    assert "{primary}" not in sheet
    expected = "" if name in CHROME_ONLY else name
    assert _theme.document_layout(name) == expected


@pytest.mark.parametrize("name", _theme.bundled_names())
def test_applying_each_theme_sets_its_own_sheet(name: str) -> None:
    app = _App()

    _theme.apply(app, name)

    assert app.sheet == _theme.qss(name)


def test_a_custom_theme_becomes_a_gallery_tile(tmp_path, monkeypatch) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    _theme.reload_user_themes()
    assert _theme.user_theme_tiles() == ()
    colors = dict(_theme.palette("craft"))
    theme_id = _theme.save_user_theme(
        "Azul propio", colors, document_layout="academic"
    )

    (tile,) = _theme.user_theme_tiles()

    assert tile.tile_id == theme_id
    assert tile.label == "Azul propio"
    assert tile.identity_id == "academic"
    assert tile.chips == tuple(colors[k] for k in _theme.TILE_CHIPS)
    _theme.delete_user_theme(theme_id)


def test_every_kind_of_theme_has_a_tile_and_a_localized_name(
    tmp_path, monkeypatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path))
    _theme.reload_user_themes()
    mine = _theme.save_user_theme("Mi tema", dict(_theme.palette("craft")))

    chrome = _theme.chrome_theme_tiles()
    stock = _theme.theme_tile("corporate")

    assert {t.tile_id for t in chrome} == {"craft", "craft_dark"}
    assert all(t.identity_id == "" for t in chrome)
    assert stock.identity_id == "corporate"
    assert _theme.theme_tile(mine).identity_id == "corporate"
    assert _theme.theme_display_name(mine) == "Mi tema"
    assert _theme.theme_display_name("corporate", "en") == "Corporate"
    assert _theme.theme_display_name("corporate", "es") == "Corporativo"
    assert _theme.theme_display_name("craft") == "Craft"
    _theme.delete_user_theme(mine)


def test_the_user_themes_dir_follows_each_operating_system(
    tmp_path, monkeypatch
) -> None:
    """Windows reads APPDATA, macOS the Library folder, others XDG."""
    monkeypatch.delenv("EPY_SUITE_THEMES_DIR", raising=False)
    monkeypatch.setattr(_theme, "_NAMESPACE", "")
    home = tmp_path / "home"
    monkeypatch.setattr(Path, "home", lambda: home)
    suffix = Path("ePy Suite") / "themes"
    monkeypatch.setattr(_theme.sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path / "roaming"))
    assert _theme.user_themes_dir() == tmp_path / "roaming" / suffix
    monkeypatch.delenv("APPDATA")
    assert _theme.user_themes_dir() == home / "AppData" / "Roaming" / suffix
    monkeypatch.setattr(_theme.sys, "platform", "darwin")
    library = home / "Library" / "Application Support"
    assert _theme.user_themes_dir() == library / suffix
    monkeypatch.setattr(_theme.sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    assert _theme.user_themes_dir() == tmp_path / "xdg" / suffix
    monkeypatch.delenv("XDG_CONFIG_HOME")
    assert _theme.user_themes_dir() == home / ".config" / suffix
