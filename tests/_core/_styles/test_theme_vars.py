"""The CSS variables and Qt palette built from an identity or a user."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from epy_export._core._styles import _theme_vars
from epy_export._core._styles._chrome import CALLOUT_KINDS

_PALETTE = {
    "page": [255, 255, 255],
    "ink": [17, 17, 17],
    "ink_muted": [102, 102, 102],
    "rule": [200, 200, 200],
    "link": [0, 0, 200],
    "accent": [200, 100, 0],
    "code_fill": [240, 240, 240],
    "code_ink": [0, 0, 0],
    "table_rule": [180, 180, 180],
    "table_stripe": [245, 245, 245],
    "table_head_fill": [20, 20, 120],
    "table_head_ink": [255, 255, 255],
    "h1": [10, 10, 10],
    "h2": [20, 20, 20],
    "series": [[1, 2, 3]],
}
_SCALE = {
    name: {"size_pt": size}
    for name, size in (
        ("body", 11),
        ("caption", 9),
        ("h1", 24),
        ("h2", 20),
        ("h3", 16),
        ("h4", 13),
    )
}
_LAYOUT = {
    "palette": _PALETTE,
    "type_scale": _SCALE,
    "headings": {
        "h1": {"weight": "bold"},
        "h2": {"weight": "bold"},
        "h3": {"weight": "regular"},
        "h4": {"weight": "regular"},
    },
    "callouts": {
        "fill_alpha": 0.2,
        "colors": {kind: [10, 20, 30] for kind in CALLOUT_KINDS},
    },
}
_FAMILIES: dict[str, Any] = {
    role: SimpleNamespace(family=family)
    for role, family in (
        ("body", "Body Sans"),
        ("heading", "Head Serif"),
        ("table", "Table Sans"),
        ("code", "Mono"),
    )
}


def test_the_series_is_not_a_named_colour() -> None:
    colours = _theme_vars.identity_colours(_LAYOUT)

    assert "series" not in colours
    assert colours["page"] == "#FFFFFF"
    assert colours["h1"] == "#0A0A0A"


def test_an_identity_becomes_variables_and_a_qt_palette() -> None:
    built = _theme_vars.identity_theme_vars(
        _LAYOUT, _FAMILIES, _theme_vars.CSS_WEIGHTS
    )

    css = built.css_vars
    assert css["bg"] == "#FFFFFF"
    assert css["heading-color"] == "#0A0A0A"
    assert css["font-family-text"] == '"Body Sans"'
    assert css["font-family-headings"] == '"Head Serif"'
    assert css["body-size"] == "11pt"
    assert css["h1-weight"] == "700"
    assert css["h3-weight"] == "400"
    assert css["h4-size"] == "13pt"
    assert css["callout-tip-border"] == "#0A141E"
    assert built.qt_palette["Window"] == "#FFFFFF"
    assert built.qt_palette["HighlightedText"] == "#FFFFFF"
    assert built.qt_palette["LinkVisited"] == "#141414"


def test_an_unknown_heading_weight_is_refused() -> None:
    with pytest.raises(KeyError, match="bold"):
        _theme_vars.identity_theme_vars(_LAYOUT, _FAMILIES, {"regular": "4"})


_USER = {
    "surface": "#FFFFFF",
    "text": "#111111",
    "muted": "#666666",
    "border": "#CCCCCC",
    "surface_alt": "#EEEEEE",
    "primary": "#003366",
    "accent": "#CC6600",
}


def test_a_user_theme_without_blocks_keeps_the_identity_fonts() -> None:
    base = {"font-family-text": '"Body Sans"', "unrelated": "kept"}

    built = _theme_vars.user_theme_vars(_USER, None, None, base)

    assert built.css_vars["font-family-text"] == '"Body Sans"'
    assert built.css_vars["unrelated"] == "kept"
    assert built.css_vars["heading-color"] == "#003366"
    assert built.css_vars["mark-bg"] == "#CC6600"
    assert built.css_vars["bg-stripe"] == "#EEEEEE"
    assert built.qt_palette["Highlight"] == "#CC6600"
    assert built.qt_palette["LinkVisited"] == "#003366"


def test_a_user_theme_with_blocks_takes_its_own_fonts_and_callouts() -> None:
    typography = {
        "heading_color": "#112233",
        "mark_color": "#445566",
        "fonts": {
            "text": "Calibri",
            "text_fallback": "Arial",
            "code": "Consolas",
        },
        "scales": {
            "text": {"size": 12, "weight": 400},
            "caption": {"size": 9, "weight": 400},
            "h1": {"size": 24, "weight": 700},
        },
    }
    callouts = {"tip": {"bg": "#DDFFDD", "border": "#00AA00"}}

    built = _theme_vars.user_theme_vars(_USER, typography, callouts, {})

    css = built.css_vars
    assert css["heading-color"] == "#112233"
    assert css["mark-bg"] == "#445566"
    assert css["font-family-text"] == '"Calibri", Arial'
    assert css["font-family-code"] == '"Consolas"'
    assert css["body-size"] == "12pt"
    assert css["body-weight"] == "400"
    assert css["caption-size"] == "9pt"
    assert "caption-weight" not in css
    assert css["h1-weight"] == "700"
    assert css["callout-tip-bg"] == "#DDFFDD"
    assert css["callout-tip-border"] == "#00AA00"


def test_font_stack_adds_the_fallback_when_there_is_one() -> None:
    assert _theme_vars.font_stack("A", None) == '"A"'
    assert _theme_vars.font_stack("A", "serif") == '"A", serif'
