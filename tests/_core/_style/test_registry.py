"""The registry of layout keys: every leaf accounted for, every entry alive."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._style import _registry
from epy_export._core._style._door import door

from ._support import LAYOUT_IDS


@pytest.mark.parametrize(
    ("pattern", "path", "fits"),
    [
        ("a.b", "a.b", True),
        ("a.b", "a.c", False),
        ("a.*.c", "a.x.c", True),
        ("a.*.c", "a.x.d", False),
        ("a.*.c", "a.c", False),
        ("a.*", "a.b.c", False),
        ("a.**", "a.b", True),
        ("a.**", "a.b.c.d", True),
        ("a.**", "a", False),
        ("a.**", "b.c", False),
    ],
)
def test_a_pattern_matches_whole_segments(
    pattern: str, path: str, fits: bool
) -> None:
    assert _registry.matches(pattern, path) is fits


def test_a_list_is_a_leaf_and_a_mapping_is_a_branch() -> None:
    style = {"a": {"b": [1, 2], "c": {"d": 1}}, "e": "x"}

    assert _registry.leaf_paths(style) == ("a.b", "a.c.d", "e")


def test_the_file_declares_its_four_groups() -> None:
    entries = _registry.registry()

    assert {e.group for e in entries.entries} == set(_registry.GROUPS)
    assert all(e.path for e in entries.entries)
    assert len(entries.group("consumed")) > len(entries.group("redundant")) > 0


def test_the_rhythm_ratios_come_from_the_data_file() -> None:
    data = json.loads(
        (_registry.SETTINGS / "style_rhythm.epyson").read_text("utf-8")
    )

    assert dict(_registry.rhythm()) == {
        "paragraph_space_ratio": data["paragraph_space_ratio"],
        "paragraph_indent_em": data["paragraph_indent_em"],
        "heading_gap_em": data["heading_gap_em"],
    }
    assert _registry.rhythm()["paragraph_space_ratio"] == 0.5


@pytest.mark.parametrize("stem", ["style_registry", "style_rhythm"])
def test_each_data_file_is_named_by_its_id(stem: str) -> None:
    data = json.loads(
        (_registry.SETTINGS / f"{stem}.epyson").read_text("utf-8")
    )

    assert data["config_id"] == stem


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_every_leaf_of_a_layout_matches_exactly_one_entry(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    for path in _registry.leaf_paths(layouts[layout_id]):
        hits = [
            e
            for e in _registry.registry().entries
            if _registry.matches(e.path, path)
        ]
        assert len(hits) == 1, (path, [h.path for h in hits])


def test_every_entry_matches_a_leaf_of_some_layout(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    leaves = {
        path
        for layout in layouts.values()
        for path in _registry.leaf_paths(layout)
    }

    dead = [
        e.path
        for e in _registry.registry().entries
        if not any(_registry.matches(e.path, leaf) for leaf in leaves)
    ]

    assert dead == []


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_consumed_paths_are_the_consumed_leaves(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    layout = layouts[layout_id]

    consumed = _registry.consumed_paths(layout)

    assert consumed
    entries = [_registry.classify(p) for p in consumed]
    assert all(e is not None and e.group == "consumed" for e in entries)
    assert "palette.link" in consumed
    assert "page.paper" not in consumed
    assert "layout_id" not in consumed


def test_a_leaf_the_registry_does_not_know_is_refused_by_name() -> None:
    style = {"layout_id": "tiny", "brand_new": {"key": 1}}

    with pytest.raises(door().LayoutError) as caught:
        _registry.consumed_paths(style)

    assert "layout 'tiny': brand_new.key: key is not in" in str(caught.value)
    assert _registry.classify("brand_new.key") is None
