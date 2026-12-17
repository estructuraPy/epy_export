"""The door's theme store: a narrowed catalogue and the save/delete hooks."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest

from epy_export._ui import _theme
from epy_export._ui.theme_store import DoorThemeStore, stored_palette


@pytest.fixture(autouse=True)
def clean_catalogue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Give every test its own empty custom-theme directory."""
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path / "themes"))
    _theme.use_namespace("")
    _theme.reload_user_themes()
    yield
    _theme.use_namespace("")
    _theme.reload_user_themes()


def test_without_a_filter_every_theme_is_offered() -> None:
    assert DoorThemeStore().ids() == _theme.names()


def test_the_ids_filter_leaves_out_chrome_only_palettes() -> None:
    document = [n for n in _theme.names() if not n.startswith("craft")]
    store = DoorThemeStore(document)
    assert store.ids() == document
    assert "craft" not in store.ids()
    assert "craft_dark" not in store.ids()


def test_an_unknown_id_in_the_filter_is_refused_by_name() -> None:
    with pytest.raises(_theme.ThemeError, match="'nope'"):
        DoorThemeStore(["nope"]).ids()


def test_the_fallback_is_the_default_theme_or_the_first_offered() -> None:
    assert DoorThemeStore().fallback_id() == _theme.DEFAULT_THEME
    others = [n for n in _theme.names() if n != _theme.DEFAULT_THEME]
    assert DoorThemeStore(others[:2]).fallback_id() == others[0]


def test_it_reads_a_bundled_theme_as_not_custom() -> None:
    store = DoorThemeStore()
    assert store.palette("technical") == _theme.palette("technical")
    assert store.display_name("technical") == _theme.display_name("technical")
    assert store.document_layout("technical") == "technical"
    assert store.is_custom("technical") is False
    assert store.stored("technical") is None
    assert store.custom_ids() == []


def test_it_saves_reads_and_deletes_a_custom_theme() -> None:
    store = DoorThemeStore()
    colors = dict(_theme.palette("technical"))
    theme_id = store.save(
        "My Own",
        colors,
        theme_id=None,
        document_layout="technical",
        typography=None,
        callouts=None,
    )
    assert store.is_custom(theme_id)
    assert store.custom_ids() == [theme_id]
    stored = store.stored(theme_id)
    assert stored is not None and stored.name == "My Own"
    store.delete(theme_id)
    assert theme_id not in store.ids()


def test_deleting_a_built_in_theme_is_refused_by_name() -> None:
    with pytest.raises(_theme.ThemeError, match="built-in"):
        DoorThemeStore().delete("craft")


def test_stored_palette_prefers_the_stored_theme_over_bundled() -> None:
    colours = {**_theme.palette("technical"), "primary": "#123456"}
    saved = _theme.save_user_theme("Mine", colours)
    stored = _theme.read_user_theme(saved)

    assert stored_palette(stored, saved) == dict(stored.palette)
    assert stored_palette(None, "technical") == _theme.palette("technical")
