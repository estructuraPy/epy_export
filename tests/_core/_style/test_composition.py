"""A page format as CSS: margins, magazine flow, comic panels, forms."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._style import StyleReader, _door
from epy_export._core._style._composition import (
    FORM_BLOCK_CLASS,
    composition_rules,
)
from epy_export._core._style._door import door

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
    style = _style(profile_id)
    declared = style["composition"].get("block_parskip_pt")
    rules = _rules(style)
    if declared is None:
        assert list(rules) == ["@page"]
    else:
        scoped = f".{FORM_BLOCK_CLASS} p"
        assert list(rules) == ["@page", scoped]
        assert rules[scoped]["margin-block"] == f"0 {declared:g}pt"


def test_the_paragraph_gap_of_a_form_never_reaches_the_body_paragraphs() -> (
    None
):
    """The owner opens the gap inside the form's blocks, not in the body."""
    style = _style("quotation")
    assert "block_parskip_pt" in style["composition"]

    selectors = list(_rules(style))

    assert "p" not in selectors
    gap_rules = [s for s in selectors if s != "@page"]
    assert gap_rules == [f".{FORM_BLOCK_CLASS} p"]
    assert all(s.startswith(f".{FORM_BLOCK_CLASS} ") for s in gap_rules)


def test_a_form_without_a_paragraph_gap_sets_only_its_margins() -> None:
    style = _style("quotation")
    composition = {
        k: v
        for k, v in style["composition"].items()
        if k != "block_parskip_pt"
    }
    plain = {**style, "composition": composition}
    assert list(_rules(plain)) == ["@page"]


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
