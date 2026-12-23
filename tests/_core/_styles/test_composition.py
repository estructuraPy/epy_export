"""A page format as CSS: margins, magazine flow, comic panels, forms."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._styles import StyleReader, _door
from epy_export._core._styles._composition import (
    composition_rules,
)
from epy_export._core._styles._door import door

from ._support import edited


def _style(profile_id: str, layout_id: str = "corporate") -> dict[str, Any]:
    from ._support import thaw

    layout = _door.load_layout(layout_id)
    return thaw(
        _door.compose_style(layout, _door.load_document_profile(profile_id))
    )


def _rules(style: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for selector, declarations in composition_rules(StyleReader(style)):
        merged.setdefault(selector, {}).update(dict(declarations))
    return merged


@pytest.mark.parametrize(
    "profile_id", ["magazine", "comic", "letter", "memo", "quotation"]
)
def test_every_composed_format_sets_its_margins(profile_id: str) -> None:
    style = _style(profile_id)
    margins = style["page"]["margins_mm"]

    page = _rules(style)["@page"]["margin"]

    assert page == (
        f"{margins['top']:g}mm {margins['outer']:g}mm "
        f"{margins['bottom']:g}mm {margins['inner']:g}mm"
    )


@pytest.mark.parametrize("profile_id", ["paper", "book", "notebook", "slides"])
def test_a_profile_without_composition_sets_only_its_margins(
    profile_id: str,
) -> None:
    assert list(_rules(_style(profile_id))) == ["@page"]


def test_the_magazine_flows_in_columns_with_a_drop_cap_and_a_pull_quote() -> (
    None
):
    style = _style("magazine")
    section = style["composition"]["grid"]["sections"][0]
    cap = style["composition"]["drop_cap"]
    quote = style["composition"]["pull_quote"]

    rules = _rules(style)

    assert rules["body"]["column-count"] == str(section["columns"])
    assert rules["body"]["column-gap"] == f"{section['gutter_mm']:g}mm"
    assert rules["body"]["column-rule"].endswith("var(--epy-rule)")
    assert rules["h1, h2"] == {"column-span": "all"}
    assert rules["h2 + p::first-letter"]["float"] == "left"
    assert rules["h2 + p::first-letter"]["font-size"] == (
        f"{cap['lines'] * 1.2:g}em"
    )
    assert rules["h2 + p::first-letter"]["font-family"] == (
        "var(--epy-font-heading)"
    )
    assert rules["blockquote"]["font-size"] == f"{quote['size_pt']:g}pt"
    assert rules["blockquote"]["margin-left"] == f"{quote['indent_mm']:g}mm"


def test_the_comic_draws_bordered_shadowed_panels_and_narration() -> None:
    style = _style("comic")
    border = style["composition"]["border"]

    rules = _rules(style)

    panel = rules["p, figure, pre"]
    assert panel["border"].startswith(f"{border['pt']:g}pt solid ")
    assert panel["box-shadow"].startswith(
        f"{border['shadow_mm']:g}mm {border['shadow_mm']:g}mm 0 "
    )
    assert panel["margin-bottom"] == (
        f"{style['composition']['row_gap_mm']:g}mm"
    )
    assert rules["blockquote"]["font-size"] == (
        f"{style['composition']['narration']['size_pt']:g}pt"
    )


@pytest.mark.parametrize("profile_id", ["letter", "memo", "quotation"])
def test_a_form_is_the_plain_flow_with_its_own_margins(
    profile_id: str,
) -> None:
    """This engine sets no rule for the blocks of a form: margins only."""
    assert list(_rules(_style(profile_id))) == ["@page"]


def test_an_unknown_composition_mode_is_refused_by_its_path() -> None:
    style = edited(_style("comic"), {"composition.mode": "spiral"})

    with pytest.raises(door().LayoutError, match="composition.mode"):
        _rules(style)


@pytest.mark.parametrize("sections", [[], "none", [3]])
def test_a_flow_without_sections_is_refused(sections: Any) -> None:
    style = edited(_style("magazine"), {"composition.grid.sections": sections})

    with pytest.raises(door().LayoutError, match="composition.grid.sections"):
        _rules(style)


def test_a_section_missing_its_gutter_is_refused_by_its_path() -> None:
    style = _style("magazine")
    first = dict(style["composition"]["grid"]["sections"][0])
    del first["gutter_mm"]
    style = edited(style, {"composition.grid.sections": [first]})

    with pytest.raises(door().LayoutError, match=r"sections\.0\.gutter_mm"):
        _rules(style)


def test_a_pull_quote_gap_is_set_only_when_the_identity_declares_it() -> None:
    plain = _rules(_style("magazine"))["blockquote"]
    declared = _rules(_style("magazine", "creative"))["blockquote"]
    gap = _style("magazine", "creative")["composition"]["pull_quote"]["gap_mm"]

    assert "margin-top" not in plain
    assert declared["margin-top"] == declared["margin-bottom"] == f"{gap:g}mm"


def test_the_big_number_takes_the_declared_size_and_the_format_colours() -> (
    None
):
    style = _style("magazine", "creative")
    big = style["composition"]["big_number"]

    rules = _rules(style)

    number = rules[".epy-big-number"]
    assert number["font-size"] == f"{big['size_pt']:g}pt"
    assert number["color"] == f"var(--epy-{big['color']})"
    assert number["font-family"] == f"var(--epy-font-{big['font']})"
    assert rules[".callout-important"]["flex-direction"] == "column"
    assert rules[".callout-important .callout-title"] == {
        "order": "1",
        "color": f"var(--epy-{big['label_color']})",
    }
    assert ".epy-big-number" not in _rules(_style("magazine"))


def test_a_pull_quote_tilt_and_shift_are_set_only_when_declared() -> None:
    style = _style("magazine", "creative")
    quote = style["composition"]["pull_quote"]

    plain = _rules(_style("magazine"))["blockquote"]
    moved = _rules(style)["blockquote"]

    assert "transform" not in plain
    assert moved["transform"] == (
        f"translateX({quote['shift_mm']:g}mm) "
        f"rotate({quote['rotate_deg']:g}deg)"
    )
    assert moved["margin-right"] == f"{abs(quote['shift_mm']):g}mm"


def test_a_tilt_without_a_shift_adds_only_the_rotation() -> None:
    style = edited(
        _style("magazine", "creative"),
        drop=("decorations.flow.pull_quote.shift_mm",),
    )

    moved = _rules(style)["blockquote"]

    assert moved["transform"].startswith("rotate(")
    assert "margin-right" not in moved


def test_a_declared_pull_quote_is_set_between_two_rules() -> None:
    plain = _rules(_style("magazine"))["blockquote"]
    ruled = _rules(_style("magazine", "creative"))["blockquote"]

    assert "border-bottom" not in plain
    assert ruled["border-bottom"] == ruled["border-top"]
