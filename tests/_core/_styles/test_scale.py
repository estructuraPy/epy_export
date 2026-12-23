"""Type scale and paragraph rhythm: points from data, never from literals."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._styles import StyleReader
from epy_export._core._styles._css import num
from epy_export._core._styles._door import door
from epy_export._core._styles._scale import paragraph_rules, scale_variables

from ._support import LAYOUT_IDS, edited

FACTORS = (1.0, 24 / 11, 0.5)


@pytest.mark.parametrize("factor", FACTORS)
@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_every_role_gets_its_size_scaled_and_its_leading_untouched(
    layout_id: str, factor: float, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    scale = layouts[layout_id]["type_scale"]
    expected: dict[str, str] = {}
    for role, spec in scale.items():
        key = role.replace("_", "-")
        expected[f"--epy-size-{key}"] = f"{num(spec['size_pt'] * factor)}pt"
        if "leading" in spec:
            expected[f"--epy-leading-{key}"] = num(spec["leading"])

    got = dict(scale_variables(StyleReader(layouts[layout_id]), factor))

    assert got == expected


SPACED = tuple(i for i in LAYOUT_IDS if i != "classic")


@pytest.mark.parametrize("layout_id", SPACED)
def test_space_separates_paragraphs_by_half_a_rhythm_unit(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    body = layouts[layout_id]["type_scale"]["body"]
    unit = body["size_pt"] * body["leading"]

    ((selector, declarations),) = paragraph_rules(
        StyleReader(layouts[layout_id]), 1.0
    )

    assert body["paragraph"] == "space"
    assert selector == "p"
    assert dict(declarations) == {
        "margin": f"0 0 {num(0.5 * unit)}pt",
        "text-indent": "0",
    }


def test_the_classic_layout_indents_its_paragraphs_as_declared(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    # classic carries the retro letterpress identity: first-line indent.
    assert layouts["classic"]["type_scale"]["body"]["paragraph"] == "indent"

    rules = dict(paragraph_rules(StyleReader(layouts["classic"]), 1.0))

    assert dict(rules["p"]) == {"margin": "0", "text-indent": "1em"}


def test_the_rhythm_unit_scales_with_the_profile_factor(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    body = layouts["corporate"]["type_scale"]["body"]
    unit = body["size_pt"] * 2 * body["leading"]

    ((_, declarations),) = paragraph_rules(
        StyleReader(layouts["corporate"]), 2.0
    )

    assert dict(declarations)["margin"] == f"0 0 {num(0.5 * unit)}pt"


def test_indent_is_one_em_and_the_first_paragraph_after_a_heading_has_none(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    style = edited(
        layouts["academic"], {"type_scale.body.paragraph": "indent"}
    )

    rules = dict(paragraph_rules(StyleReader(style), 1.0))

    assert dict(rules["p"]) == {"margin": "0", "text-indent": "1em"}
    assert dict(rules["h1 + p, h2 + p, h3 + p, h4 + p"]) == {
        "text-indent": "0"
    }


def test_an_unknown_paragraph_mode_is_refused_by_its_path(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    style = edited(layouts["academic"], {"type_scale.body.paragraph": "wide"})

    with pytest.raises(door().LayoutError, match="type_scale.body.paragraph"):
        paragraph_rules(StyleReader(style), 1.0)
