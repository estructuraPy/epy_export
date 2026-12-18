"""Tables and callouts: pens, head, stripe, padding and the callout kinds."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._style import StyleReader, compile_style
from epy_export._core._style._css import num
from epy_export._core._style._door import door
from epy_export._core._style._registry import rhythm
from epy_export._core._style._structure import (
    callout_rules,
    hex_colour,
    table_rules,
)

from ._support import LAYOUT_IDS, declared, edited


def _merged(rules: Any) -> dict[str, dict[str, str]]:
    merged: dict[str, dict[str, str]] = {}
    for selector, declarations in rules:
        merged.setdefault(selector, {}).update(dict(declarations))
    return merged


def _tables(layout: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    return _merged(table_rules(StyleReader(layout)))


def _callouts(layout: Mapping[str, Any]) -> dict[str, dict[str, str]]:
    return _merged(callout_rules(StyleReader(layout)))


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_a_table_takes_padding_and_stripe_from_its_layout(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    layout = layouts[layout_id]
    spec = layout["tables"]

    rules = _tables(layout)

    pad = spec["cell_pad_pt"]
    assert rules["th, td"]["padding"] == f"{num(pad['y'])}pt {num(pad['x'])}pt"
    assert ("tbody tr:nth-child(even) td" in rules) == spec["stripe"]
    assert rules["table, th, td"]["color"] == "var(--epy-table-ink)"
    assert rules["thead th"]["font-weight"] == str(
        {"regular": 400, "bold": 700}[spec["head_weight"]]
    )


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_head_is_filled_or_ruled_as_declared(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    layout = layouts[layout_id]

    head = _tables(layout)["thead th"]

    assert ("background" in head) == (layout["tables"]["head_style"] == "fill")
    assert "border-bottom" in head


def test_a_grid_table_rules_every_cell_and_the_others_the_rows() -> None:
    from epy_export._core._style._door import load_layout

    grid = _tables(load_layout("technical"))
    rows = _tables(load_layout("corporate"))

    assert "th, td" in grid and "border" in grid["th, td"]
    assert "tbody tr + tr td" not in grid
    assert "tbody tr + tr td" in rows


def test_a_declared_ruling_replaces_the_plain_pens(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    rules = _tables(layouts["handwritten"])

    assert rules["table"]["border-top"] == "none"
    assert rules["table"]["border-bottom"] == "0.9pt solid var(--epy-ink)"
    assert rules["thead th"]["border-bottom"] == "0.9pt solid var(--epy-ink)"
    assert (
        rules["tbody tr + tr td"]["border-top"]
        == "0.45pt solid var(--epy-table-rule)"
    )


def test_a_double_pen_is_the_stroke_plus_twice_the_second(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = edited(
        layouts["handwritten"],
        {
            "tables.ruling.pens.bottom": {
                "color": "ink",
                "pt": 1.0,
                "second_pt": 0.5,
            }
        },
    )

    assert _tables(layout)["table"]["border-bottom"] == (
        "2pt double var(--epy-ink)"
    )


def test_a_plain_head_pen_of_zero_falls_back_to_the_inner_pen(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    rules = _tables(layouts["corporate"])

    assert layouts["corporate"]["tables"]["rule_pt"]["head"] == 0
    assert (
        rules["thead th"]["border-bottom"]
        == rules["tbody tr + tr td"]["border-top"]
    )


@pytest.mark.parametrize(
    ("edits", "path"),
    [
        ({"tables.rules": "dotted"}, "tables.rules"),
        ({"tables.head_style": "bold"}, "tables.head_style"),
        ({"tables.head_weight": "heavy"}, "tables.head_weight"),
        ({"tables.stripe": "yes"}, "tables.stripe"),
        ({"tables.ruling.pens.top": "thick"}, "tables.ruling.pens.top"),
    ],
)
def test_an_unknown_table_treatment_is_refused_by_its_path(
    edits: dict[str, Any],
    path: str,
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = edited(layouts["handwritten"], edits)

    with pytest.raises(door().LayoutError, match=path):
        _tables(layout)


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_every_kind_gets_its_colour_and_a_title(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    layout = layouts[layout_id]
    kinds = list(layout["callouts"]["colors"])

    rules = _callouts(layout)

    assert kinds
    for kind in kinds:
        colour = hex_colour(layout["callouts"]["colors"][kind])
        assert colour in rules[f".callout-{kind} .callout-title"]["color"]
        assert f".callout-{kind}" in rules
    assert rules[".callout"]["border-radius"] == (
        f"{num(layout['callouts']['radius_pt'])}pt"
    )


def test_a_box_a_bar_and_a_label_are_drawn_differently(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    box = _callouts(layouts["classic"])[".callout-note"]
    bar = _callouts(layouts["corporate"])[".callout-note"]
    label = _callouts(layouts["technical"])[".callout-note"]
    ratios = rhythm()

    assert box["border"].startswith(
        f"{num(ratios['callout_box_border_em'])}em"
    )
    assert bar["border-left"].startswith(
        f"{num(layouts['corporate']['callouts']['bar_pt'])}pt solid"
    )
    assert bar["border"] == "none"
    assert label == {"border": "none", "background": "none"}


def test_a_callout_is_kept_whole_only_when_the_layout_says_so(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    assert _callouts(layouts["classic"])[".callout"]["break-inside"] == "avoid"
    assert "break-inside" not in _callouts(layouts["corporate"])[".callout"]
    off = edited(layouts["classic"], {"callouts.keep_whole": False})
    assert "break-inside" not in _callouts(off)[".callout"]


def test_the_title_case_is_a_text_transform(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    rules = _callouts(layouts["technical"])

    assert rules[".callout-note .callout-title"]["text-transform"] == (
        "uppercase"
    )


@pytest.mark.parametrize(
    ("edits", "path"),
    [
        ({"callouts.style": "ribbon"}, "callouts.style"),
        ({"callouts.title_weight": "heavy"}, "callouts.title_weight"),
        ({"callouts.title_case": "lower"}, "callouts.title_case"),
        ({"callouts.colors.note": [1, 2]}, "colour"),
        ({"callouts.colors.note": [1, 2, 999]}, "colour"),
        ({"callouts.colors.note": "red"}, "colour"),
    ],
)
def test_an_unknown_callout_treatment_is_refused(
    edits: dict[str, Any],
    path: str,
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = edited(layouts["corporate"], edits)

    with pytest.raises(door().LayoutError, match=path):
        _callouts(layout)


def test_the_stylesheet_carries_the_tables_and_callouts(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    sheet = compile_style(
        layouts["handwritten"],
        type_scale_factor=1.0,
        fonts=fonts["handwritten"],
    )

    assert declared(sheet.css, "thead th")["font-weight"] == "400"
    assert ".callout-tip" in sheet.css
    assert declared(sheet.css, "table, th, td")["font-family"] == (
        "var(--epy-font-table)"
    )


def test_a_callout_ratio_the_layout_declares_wins_over_the_engine_rhythm(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = {
        **layouts["classic"],
        "callouts": {
            **layouts["classic"]["callouts"],
            "pad_y_em": 0.9,
            "pad_x_em": 1.1,
            "gap_em": 0.7,
            "box_border_em": 0.12,
        },
    }
    rules = _callouts(layout)
    assert rules[".callout"]["padding"] == "0.9em 1.1em"
    assert rules[".callout"]["margin"] == "0.7em 0"
    if layout["callouts"]["style"] == "box":
        assert rules[".callout-note"]["border"].startswith("0.12em")


def test_a_layout_that_declares_no_callout_ratio_keeps_the_engine_rhythm(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    base = dict(layouts["classic"]["callouts"])
    for name in ("pad_y_em", "pad_x_em", "gap_em", "box_border_em"):
        base.pop(name, None)
    rules = _callouts({**layouts["classic"], "callouts": base})
    assert rules[".callout"]["padding"] == "0.5em 0.75em"

