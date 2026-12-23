"""Tests for ``epy_export._core._markdown_writers._labels``."""

from __future__ import annotations

from epy_export._core._markdown_writers._labels import next_label_suffix


def test_next_label_suffix_increments():
    assert next_label_suffix("{#fig-1}\n{#fig-2}\n", "fig") == "3"


def test_next_label_suffix_starts_at_one():
    assert next_label_suffix("no labels", "tbl") == "1"


def test_next_label_suffix_ignores_other_kinds():
    text = "{#fig-1}\n{#tbl-1}\n{#tbl-2}\n"
    assert next_label_suffix(text, "fig") == "2"
    assert next_label_suffix(text, "tbl") == "3"


def test_next_label_suffix_ignores_named_labels():
    assert next_label_suffix("{#fig-capacity}\n{#fig-4}\n", "fig") == "5"
