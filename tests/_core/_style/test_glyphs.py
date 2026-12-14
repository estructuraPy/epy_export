"""A glyph the role font lacks: companion run, report, or named refusal."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._style import _glyphs
from epy_export._core._style._door import door

SPAN = '<span class="epy-companion">{}</span>'


def test_text_the_font_draws_is_only_escaped(fonts: Mapping[str, Any]) -> None:
    html, substitutions = _glyphs.wrap_companion_text(
        "a < b & c", fonts["technical"], "body"
    )

    assert html == "a &lt; b &amp; c"
    assert substitutions == ()


@pytest.mark.parametrize("char", ["φ", "±", "Δ"])
def test_handwritten_sets_a_missing_glyph_in_the_companion(
    char: str, fonts: Mapping[str, Any], caplog: pytest.LogCaptureFixture
) -> None:
    with caplog.at_level(logging.WARNING, logger="epy_export.style"):
        html, substitutions = _glyphs.wrap_companion_text(
            f"x{char}y", fonts["handwritten"], "body"
        )

    assert html == "x" + SPAN.format(char) + "y"
    assert [s.char for s in substitutions] == [char]
    assert substitutions[0].companion_asset == "font_roboto_condensed"
    assert "'handwritten'" in caplog.text
    assert "font_roboto_condensed" in caplog.text
    assert char in caplog.text


@pytest.mark.parametrize("layout_id", ["technical", "handwritten"])
def test_a_glyph_in_no_font_is_refused_naming_it_and_the_role(
    layout_id: str, fonts: Mapping[str, Any]
) -> None:
    with pytest.raises(door().MissingGlyphError) as caught:
        _glyphs.wrap_companion_text("go \u2192", fonts[layout_id], "body")

    message = str(caught.value)
    assert "'\u2192' (U+2192)" in message
    assert "'body' font" in message
    assert f"layout {layout_id!r}" in message


def test_a_fragment_keeps_its_markup_and_wraps_only_text_nodes(
    fonts: Mapping[str, Any],
) -> None:
    fragment = (
        '<p class="a" data-x=\'1"2\' hidden>\u03c6 &amp; <b>\u00b1</b><br/>'
        "<!-- note --></p>"
    )

    html, substitutions = _glyphs.wrap_companion_html(
        fragment, fonts["handwritten"], "body"
    )

    assert html == (
        '<p class="a" data-x="1&quot;2" hidden>'
        + SPAN.format("\u03c6")
        + " &amp; <b>"
        + SPAN.format("\u00b1")
        + "</b><br /><!-- note --></p>"
    )
    assert [s.char for s in substitutions] == ["\u03c6", "\u00b1"]


def test_script_and_style_text_is_left_alone(fonts: Mapping[str, Any]) -> None:
    fragment = "<style>a{content:'\u03c6'}</style><script>1<2</script>\u03c6"

    html, substitutions = _glyphs.wrap_companion_html(
        fragment, fonts["handwritten"], "body"
    )

    assert html == (
        "<style>a{content:'\u03c6'}</style><script>1<2</script>"
        + SPAN.format("\u03c6")
    )
    assert len(substitutions) == 1
