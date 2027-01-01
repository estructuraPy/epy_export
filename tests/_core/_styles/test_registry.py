"""The registry of layout keys: every leaf accounted for, every entry alive."""

from __future__ import annotations

import json
from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._loaders import SETTINGS
from epy_export._core._styles import _registry
from epy_export._core._styles._door import door
from epy_export._core._styles._identity_css import identity_css, identity_ids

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
        (SETTINGS / "style_rhythm.epyson").read_text(encoding="utf-8")
    )

    assert dict(_registry.rhythm()) == {
        key: value
        for key, value in data.items()
        if key.endswith(("_ratio", "_em"))
    }
    assert {
        "paragraph_space_ratio",
        "paragraph_indent_em",
        "heading_gap_em",
        "drop_cap_line_em",
    } <= set(_registry.rhythm())
    assert _registry.rhythm()["paragraph_space_ratio"] == 0.5


@pytest.mark.parametrize("stem", ["style_registry", "style_rhythm"])
def test_each_data_file_is_named_by_its_id(stem: str) -> None:
    data = json.loads(
        (SETTINGS / f"{stem}.epyson").read_text(encoding="utf-8")
    )

    assert data["setting_id"] == stem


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


def test_every_entry_names_a_known_reader() -> None:
    readers = {e.reader for e in _registry.registry().entries}

    assert readers <= set(_registry.READERS)
    assert {e.reader for e in _registry.registry().group("consumed")} == set(
        _registry.READERS
    )


def test_a_reader_other_than_the_two_is_refused_in_the_file(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    data = {
        "consumed": [{"path": "a.b", "reader": "elsewhere"}],
        "deferred": [],
        "metadata": [],
        "redundant": [],
    }
    monkeypatch.setattr(_registry, "_read", lambda _stem: data)
    _registry.registry.cache_clear()
    try:
        with pytest.raises(door().LayoutError, match="reader 'elsewhere'"):
            _registry.registry()
    finally:
        monkeypatch.undo()
        _registry.registry.cache_clear()


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_each_leaf_has_one_reader_and_the_readers_share_none(
    layout_id: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    layout = layouts[layout_id]

    style = _registry.consumed_paths(layout, _registry.STYLE)
    drawn = _registry.consumed_paths(layout, _registry.DECORATIONS)

    assert style and drawn
    assert style.isdisjoint(drawn)
    assert all(p.startswith("decorations.") for p in drawn)
    assert "decorations.chapter_opener.title_color" in style
    assert "decorations.cover" in drawn


def test_the_default_reader_is_the_stylesheet(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = layouts["handwritten"]

    assert _registry.consumed_paths(layout) == _registry.consumed_paths(
        layout, _registry.STYLE
    )


def test_an_unknown_reader_is_refused_by_name(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    with pytest.raises(door().LayoutError, match="reader 'printer'"):
        _registry.consumed_paths(layouts["corporate"], "printer")


def test_a_deferred_key_names_its_stage_and_why() -> None:
    import json

    data = json.loads(
        (SETTINGS / "style_registry.epyson").read_text(encoding="utf-8")
    )

    for item in data["deferred"]:
        assert item["stage"].startswith("X"), item["path"]
        assert item["req"].startswith("REQ-X"), item["path"]
        assert len(item["reason"]) > 20, item["path"]
    entries = _registry.registry().group("deferred")
    assert all(e.note for e in entries)


def test_every_unknown_key_of_a_layout_is_named_at_once() -> None:
    style = {
        "layout_id": "tiny",
        "decorations": {"flow": {"future": 1, "later": [2]}},
        "brand_new": 1,
    }

    with pytest.raises(door().LayoutError) as caught:
        _registry.consumed_paths(style)

    message = str(caught.value)
    assert message.startswith("layout 'tiny': ")
    for path in (
        "decorations.flow.future",
        "decorations.flow.later",
        "brand_new",
    ):
        assert path in message
    assert "3 keys are not in the engine X style registry" in message


def test_the_flow_art_of_creative_is_read_by_the_decoration_drawer(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = layouts["creative"]

    drawn = _registry.consumed_paths(layout, _registry.DECORATIONS)
    composed = _registry.consumed_paths(layout, _registry.COMPOSITION)

    assert {"decorations.flow.opening", "decorations.flow.folio"} <= drawn
    assert composed
    assert all(p.startswith("decorations.flow.") for p in composed)
    assert "decorations.flow.big_number.size_pt" in composed
    assert composed.isdisjoint(drawn)


def test_a_composition_key_names_the_composed_path_it_is_read_from() -> None:
    entries = [
        e
        for e in _registry.registry().group("consumed")
        if e.reader == _registry.COMPOSITION
    ]

    assert entries
    for entry in entries:
        assert entry.via == entry.path.replace(
            "decorations.flow.", "composition."
        )


def test_the_composition_keys_are_read_by_the_composition_rules(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    from epy_export._core._styles._composition import composition_rules
    from epy_export._core._styles._door import (
        compose_style,
        load_document_profile,
    )
    from epy_export._core._styles._reader import StyleReader

    layout = layouts["creative"]
    style = compose_style(layout, load_document_profile("magazine"))
    reader = StyleReader(style)

    composition_rules(reader)

    for path in _registry.consumed_paths(layout, _registry.COMPOSITION):
        entry = _registry.classify(path)
        assert entry is not None
        assert entry.via in reader.paths, entry.via
        leaf = path.split(".", 2)[2]
        declared = layout["decorations"]["flow"]
        for key in leaf.split("."):
            declared = declared[key]
        assert reader.get(entry.via) == declared


def test_the_undrawn_keys_of_a_layout_are_listed_with_reason_and_stage(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    assert _registry.undrawn(layouts["creative"]) == ()
    assert _registry.undrawn(layouts["corporate"]) == ()
    missed = _registry.undrawn(layouts["creative"], "callouts")
    assert missed
    assert all(m.path.startswith("callouts.") for m in missed)
    assert all(m.reason and m.stage for m in missed)
    assert _registry.undrawn(layouts["creative"], "nothing") == ()


def test_the_latex_only_table_placement_is_accounted_for_not_ignored() -> None:
    """``tables.keep_with_heading`` is read by the LaTeX engine of epy_docs."""
    entries = _registry.registry().group("redundant")
    entry = next(e for e in entries if e.path == "tables.keep_with_heading")
    assert "LaTeX" in entry.note and "engine X" in entry.note


def test_every_style_key_epy_docs_declares_is_registered() -> None:
    # Both engines read one layout catalogue: a key epy_docs adds without an
    # entry here breaks every app that styles itself with that layout.
    unknown = {
        (layout_id, path)
        for layout_id in door().list_layout_ids()
        for path in _registry.leaf_paths(door().load_layout(layout_id))
        if _registry.classify(path) is None
    }

    assert unknown == set()


def test_every_identity_composes_with_every_format_epy_docs_publishes() -> (
    None
):
    for identity_id in identity_ids():
        for format_id in (None, *door().list_document_profile_ids()):
            assert identity_css(identity_id, format_id)
