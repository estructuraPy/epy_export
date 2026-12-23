"""Heading roles: colour by role, weight, case, rule, numbering and run-in."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._styles import StyleReader
from epy_export._core._styles._css import num
from epy_export._core._styles._door import door
from epy_export._core._styles._headings import (
    HEADING_LEVELS,
    heading_rules,
)

from ._support import LAYOUT_IDS, edited

WEIGHTS = {"regular": "400", "bold": "700"}
CASES = {
    "none": ("none", "normal"),
    "upper": ("uppercase", "normal"),
    "small_caps": ("none", "small-caps"),
}


def _rules(
    layout: Mapping[str, Any], fonts: Any, factor: float = 1.0
) -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for selector, declarations in heading_rules(
        StyleReader(layout), factor, fonts
    ):
        merged.setdefault(selector, {}).update(dict(declarations))
    return merged


def _var(role: str) -> str:
    return f"var(--epy-{role.replace('_', '-')})"


@pytest.mark.parametrize("level", HEADING_LEVELS)
@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_a_level_takes_its_style_from_the_layout(
    layout_id: str,
    level: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts[layout_id]
    head = layout["headings"][level]
    scale = layout["type_scale"][level]

    got = _rules(layout, fonts[layout_id])[level]

    assert got["font-size"] == f"var(--epy-size-{level})"
    assert got["line-height"] == f"var(--epy-leading-{level})"
    assert got["color"] == _var(head["color"])
    assert got["font-weight"] == WEIGHTS[head["weight"]]
    assert got["font-style"] == head["style"]
    assert got["text-align"] == head["align"]
    assert (got["text-transform"], got["font-variant-caps"]) == CASES[
        scale["case"]
    ]
    assert got["break-before"] == ("page" if scale["new_page"] else "auto")
    if head["run_in"]:
        assert got["display"] == "inline"
        assert got["margin"] == "0 0.5em 0 0"
    else:
        assert "display" not in got
        assert got["margin"] == (
            f"{num(scale['space_before_pt'])}pt 0 "
            f"{num(scale['space_after_pt'])}pt"
        )
    colour = _var(head["rule_color"])
    width = head["rule_pt"]
    expected_rule = {
        "none": {},
        "above": {"border-top": f"{num(width)}pt solid {colour}"},
        "below": {"border-bottom": f"{num(width)}pt solid {colour}"},
        "double_below": {
            "border-bottom": f"{num(3 * width)}pt double {colour}"
        },
    }[head["rule"]]
    assert {k: v for k, v in got.items() if k.startswith("border")} == (
        expected_rule
    )


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_levels_share_the_heading_font_and_keep_with_next(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    got = _rules(layouts[layout_id], fonts[layout_id])[
        ", ".join(HEADING_LEVELS)
    ]

    assert got["font-family"] == "var(--epy-font-heading)"
    # Each level sets its own leading; the shared rule must not carry one
    # that the level rule would have to fight.
    assert "line-height" not in got
    assert got["break-after"] == "avoid"
    assert got["break-inside"] == "avoid"


@pytest.mark.parametrize("factor", [1.0, 2.0])
def test_the_spaces_scale_with_the_profile_factor(
    factor: float,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    scale = layouts["corporate"]["type_scale"]["h2"]

    got = _rules(layouts["corporate"], fonts["corporate"], factor)["h2"]

    assert got["margin"] == (
        f"{num(scale['space_before_pt'] * factor)}pt 0 "
        f"{num(scale['space_after_pt'] * factor)}pt"
    )


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_numbering_follows_the_layout_flag(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts[layout_id]
    rules = _rules(layout, fonts[layout_id])

    if not layout["headings"]["numbering"]:
        assert layout_id == "handwritten"
        assert not [s for s in rules if "before" in s or s == "body"]
        return
    assert rules["body"] == {"counter-reset": "epy-h1"}
    colour = _var(layout["headings"]["number_color"])
    chain = ""
    for index, level in enumerate(HEADING_LEVELS):
        chain += (' "." ' if chain else "") + f"counter(epy-{level})"
        assert rules[f"{level}::before"] == {
            "content": chain,
            "color": colour,
            "margin-inline-end": "0.5em",
        }
        assert rules[level]["counter-increment"] == f"epy-{level}"
        reset = rules[level].get("counter-reset")
        assert reset == (
            f"epy-{HEADING_LEVELS[index + 1]}"
            if index + 1 < len(HEADING_LEVELS)
            else None
        )
    unnumbered = ", ".join(f"{level}.unnumbered" for level in HEADING_LEVELS)
    assert rules[unnumbered] == {"counter-increment": "none"}
    assert rules[unnumbered.replace(".unnumbered", ".unnumbered::before")] == {
        "content": "none"
    }


@pytest.mark.parametrize(
    ("kind", "key", "width"),
    [
        ("above", "border-top", "2"),
        ("below", "border-bottom", "2"),
        ("double_below", "border-bottom", "6"),
        ("none", None, None),
    ],
)
def test_a_rule_kind_draws_its_border_in_the_declared_colour(
    kind: str,
    key: str | None,
    width: str | None,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = edited(
        layouts["corporate"],
        {
            "headings.h2.rule": kind,
            "headings.h2.rule_pt": 2,
            "headings.h2.rule_color": "h3",
        },
    )

    got = _rules(layout, fonts["corporate"])["h2"]

    borders = {k: v for k, v in got.items() if k.startswith("border")}
    if key is None:
        assert borders == {}
    else:
        style = "double" if kind == "double_below" else "solid"
        assert borders == {key: f"{width}pt {style} var(--epy-h3)"}


def test_a_run_in_heading_is_inline_and_its_paragraph_continues_it(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["corporate"], {"headings.h3.run_in": True})

    rules = _rules(layout, fonts["corporate"])

    assert rules["h3"]["display"] == "inline"
    assert rules["h3 + p"] == {"display": "inline", "text-indent": "0"}
    assert "h2 + p" not in rules


def test_small_caps_is_allowed_where_the_font_carries_smcp(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    rules = _rules(layouts["academic"], fonts["academic"])

    assert rules["h1"]["font-variant-caps"] == "small-caps"


@pytest.mark.parametrize(
    ("weight", "style", "face"),
    [
        ("regular", "normal", "regular"),
        ("bold", "normal", "bold"),
        ("regular", "italic", "italic"),
        ("bold", "italic", "bold_italic"),
    ],
)
def test_small_caps_is_refused_when_the_exact_face_lacks_smcp(
    weight: str,
    style: str,
    face: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = edited(
        layouts["corporate"],
        {
            "type_scale.h2.case": "small_caps",
            "headings.h2.weight": weight,
            "headings.h2.style": style,
        },
    )

    with pytest.raises(door().LayoutError) as caught:
        _rules(layout, fonts["corporate"])

    message = str(caught.value)
    assert "type_scale.h2.case" in message
    assert f"the {face!r} file of font 'font_arial_narrow'" in message


@pytest.mark.parametrize(
    "path",
    [
        "headings.h1.rule",
        "headings.h1.weight",
        "headings.h1.style",
        "headings.h1.align",
        "type_scale.h1.case",
    ],
)
def test_an_unknown_value_is_refused_by_its_path(
    path: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = edited(layouts["corporate"], {path: "sideways"})

    with pytest.raises(door().LayoutError, match=path.replace(".", r"\.")):
        _rules(layout, fonts["corporate"])


def test_a_colour_role_the_palette_lacks_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["corporate"], {"headings.h1.color": "magenta"})

    with pytest.raises(door().LayoutError, match="palette.magenta"):
        _rules(layout, fonts["corporate"])
