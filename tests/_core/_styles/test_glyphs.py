"""A glyph the role font lacks: companion run, report, or named refusal."""

from __future__ import annotations

import logging
from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._styles import _glyphs
from epy_export._core._styles._door import door

SPAN = '<span class="epy-companion">{}</span>'


def test_text_the_font_draws_is_only_escaped(fonts: Mapping[str, Any]) -> None:
    html, substitutions = _glyphs.wrap_companion_text(
        "a < b & c", fonts["technical"], "body"
    )

    assert html == "a &lt; b &amp; c"
    assert substitutions == ()


@pytest.mark.parametrize("char", ["φ", "±", "Δ"])
def test_handwritten_sets_a_missing_glyph_in_the_companion(
    char: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
    caplog: pytest.LogCaptureFixture,
) -> None:
    # The companion is whatever the layout declares, never a name this
    # test remembers: the identity owner changed it once already.
    companion = layouts["handwritten"]["fonts"]["missing_glyphs"]["asset_id"]

    with caplog.at_level(logging.WARNING, logger="epy_export.style"):
        html, substitutions = _glyphs.wrap_companion_text(
            f"x{char}y", fonts["handwritten"], "body"
        )

    assert html == "x" + SPAN.format(char) + "y"
    assert [s.char for s in substitutions] == [char]
    assert substitutions[0].companion_asset == companion
    assert "'handwritten'" in caplog.text
    assert companion in caplog.text
    assert char in caplog.text


@pytest.mark.parametrize("layout_id", ["technical", "handwritten"])
def test_a_glyph_in_no_font_is_refused_naming_it_and_the_role(
    layout_id: str, fonts: Mapping[str, Any]
) -> None:
    # U+4E2D (a CJK ideograph) is in no font of either layout: not in the
    # role font, not in the companion and not in the last resort.
    with pytest.raises(door().MissingGlyphError) as caught:
        _glyphs.wrap_companion_text("ok \u4e2d", fonts[layout_id], "body")

    message = str(caught.value)
    assert "'\u4e2d' (U+4E2D)" in message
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
