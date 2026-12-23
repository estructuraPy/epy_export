"""Picking a theme out of a catalogue."""

from __future__ import annotations

from epy_export._core._styles import _pick as _themes

CATALOGUE = {"a": 1, "b": 2, "c": 3}


def test_the_requested_theme_wins() -> None:
    assert _themes.pick(CATALOGUE, "c", "b") == 3


def test_an_unknown_request_falls_to_the_default() -> None:
    assert _themes.pick(CATALOGUE, "zzz", "b") == 2


def test_no_request_falls_to_the_default() -> None:
    assert _themes.pick(CATALOGUE, None, "b") == 2


def test_without_the_default_the_first_entry_answers() -> None:
    assert _themes.pick(CATALOGUE, None, "zzz") == 1


def test_an_empty_catalogue_answers_nothing() -> None:
    assert _themes.pick({}, "a", "b") is None
