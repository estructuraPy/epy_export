"""Colour arithmetic, the ``:root`` block and the Qt stylesheet."""

from __future__ import annotations

import pytest

from epy_export._core._styles import _chrome


def test_hex_and_rgb_round_trip() -> None:
    assert _chrome.hex_to_rgb("#FFFFFF") == (255, 255, 255)
    assert _chrome.hex_to_rgb("#ff0000") == (255, 0, 0)
    assert _chrome.rgb_to_hex([0, 128, 255]) == "#0080FF"
    assert _chrome.rgb_to_hex((1, 2, 3)) == "#010203"


def test_blend_runs_from_the_first_colour_to_the_second() -> None:
    assert _chrome.blend("#FF0000", "#0000FF", 0.0) == "#FF0000"
    assert _chrome.blend("#FF0000", "#0000FF", 1.0) == "#0000FF"
    assert _chrome.blend("#000000", "#FFFFFF", 0.5) == "#7F7F7F"


def test_lighten_and_darken_move_toward_white_and_black() -> None:
    assert _chrome.lighten("#000000", 0.5) == "#7F7F7F"
    assert _chrome.darken("#FFFFFF", 0.1) == "#E5E5E5"


def test_a_colour_is_dark_below_half_luminance() -> None:
    assert _chrome.is_dark("#000000") is True
    assert _chrome.is_dark("#FFFFFF") is False
    assert _chrome.is_dark("#888888") is False
    assert _chrome.is_dark("#666666") is True


def test_contrast_text_is_white_over_dark_and_black_over_light() -> None:
    assert _chrome.contrast_text("#000000") == "#FFFFFF"
    assert _chrome.contrast_text("#FFFFFF") == "#000000"


def test_callout_colours_thin_each_kind_toward_the_page() -> None:
    block = {
        "fill_alpha": 0.5,
        "colors": {kind: [255, 0, 0] for kind in _chrome.CALLOUT_KINDS},
    }

    out = _chrome.callout_colours(block, "#FFFFFF")

    assert len(out) == 2 * len(_chrome.CALLOUT_KINDS)
    assert out["callout-note-border"] == "#FF0000"
    assert out["callout-caution-bg"] == "#FF7F7F"


def test_root_block_lists_every_variable() -> None:
    assert _chrome.root_block({}) == ""
    assert _chrome.root_block({"fg": "#111111", "bg": "#fff"}) == (
        ":root {\n    --fg: #111111;\n    --bg: #fff;\n}"
    )


def test_require_var_names_the_theme_and_the_variable() -> None:
    assert _chrome.require_var({"bg": "#fff"}, "bg", "t") == "#fff"
    with pytest.raises(_chrome.ThemeDeclarationError, match="'t'.*'fg'"):
        _chrome.require_var({"bg": "#fff"}, "fg", "t")


def test_chrome_qss_paints_every_zone_from_the_colours() -> None:
    sheet = _chrome.chrome_qss(
        window="#FFFFFF",
        text="#000000",
        base="#F0F0F0",
        highlight="#0969DA",
        highlight_text="#FFFFFF",
        border="#CCCCCC",
    )

    for selector in ("QToolBar", "QMenu", "QTabBar::tab:selected", "QToolTip"):
        assert selector in sheet
    assert "#0969DA" in sheet
    assert _chrome.blend("#000000", "#FFFFFF", 0.94) in sheet


_PALETTE = {
    "Window": "#FFFFFF",
    "WindowText": "#000000",
    "Base": "#F0F0F0",
    "Highlight": "#0969DA",
    "HighlightedText": "#FFFFFF",
}


def test_a_theme_stylesheet_reads_what_the_theme_declares() -> None:
    sheet = _chrome.themed_qss("t", _PALETTE, {"border": "#CCCCCC"})

    assert sheet == _chrome.chrome_qss(
        window="#FFFFFF",
        text="#000000",
        base="#F0F0F0",
        highlight="#0969DA",
        highlight_text="#FFFFFF",
        border="#CCCCCC",
    )


def test_a_theme_without_a_window_colour_is_refused_by_name() -> None:
    with pytest.raises(
        _chrome.ThemeDeclarationError, match="'bare'.*palette role 'Window'"
    ):
        _chrome.themed_qss("bare", {}, {})


def test_a_theme_without_a_border_is_refused_by_name() -> None:
    with pytest.raises(
        _chrome.ThemeDeclarationError, match="'t'.*CSS variable 'border'"
    ):
        _chrome.themed_qss("t", _PALETTE, {})
