"""Reading a layout by path: what is recorded, what is refused, and how."""

from __future__ import annotations

from typing import Any

import pytest

from epy_export._core._styles import StyleReader
from epy_export._core._styles._door import door

STYLE: dict[str, Any] = {
    "layout_id": "tiny",
    "a": {"b": {"c": 3, "kind": "left"}, "rgb": [1, 2, 3]},
    "flag": True,
}


def test_a_leaf_is_returned_and_recorded() -> None:
    reader = StyleReader(STYLE)

    assert reader.get("a.b.c") == 3
    assert reader.get("a.rgb") == [1, 2, 3]
    assert reader.paths == {"a.b.c", "a.rgb"}


def test_a_branch_is_returned_but_not_recorded() -> None:
    reader = StyleReader(STYLE)

    assert reader.get("a.b") == STYLE["a"]["b"]
    assert reader.paths == frozenset()


@pytest.mark.parametrize("path", ["a.b.missing", "zzz", "a.b.c.deeper"])
def test_a_missing_key_is_refused_by_its_path(path: str) -> None:
    with pytest.raises(door().LayoutError) as caught:
        StyleReader(STYLE).get(path)

    assert str(caught.value) == (
        f"layout 'tiny': {path}: required key is missing"
    )


def test_an_optional_key_is_none_when_absent_and_recorded_when_present() -> (
    None
):
    reader = StyleReader(STYLE)

    assert reader.maybe("a.b.none") is None
    assert reader.maybe("a.b") == STYLE["a"]["b"]
    assert reader.maybe("flag") is True
    assert reader.paths == {"flag"}


def test_children_lists_the_keys_in_order() -> None:
    assert StyleReader(STYLE).children("a.b") == ("c", "kind")


def test_children_of_a_leaf_is_refused() -> None:
    with pytest.raises(door().LayoutError, match="a.b.c: expected an object"):
        StyleReader(STYLE).children("a.b.c")


def test_choice_maps_the_value_and_names_a_bad_one() -> None:
    reader = StyleReader(STYLE)

    assert reader.choice("a.b.kind", {"left": 1, "right": 2}) == 1
    with pytest.raises(door().LayoutError, match=r"a.b.kind: 'left' is not"):
        reader.choice("a.b.kind", {"right": 2})
    with pytest.raises(door().LayoutError, match=r"a.b.c: 3 is not"):
        reader.choice("a.b.c", {"right": 2})


def test_number_accepts_numbers_and_names_anything_else() -> None:
    reader = StyleReader(STYLE)

    assert reader.number("a.b.c") == 3.0
    for path in ("flag", "a.b.kind"):
        with pytest.raises(door().LayoutError, match=f"{path}: expected a n"):
            reader.number(path)


def test_boolean_accepts_booleans_and_names_anything_else() -> None:
    reader = StyleReader(STYLE)

    assert reader.boolean("flag") is True
    for path in ("a.b.c", "a.b.kind"):
        with pytest.raises(
            door().LayoutError, match=f"{path}: expected true or false"
        ):
            reader.boolean(path)
    assert "flag" in reader.paths


@pytest.mark.parametrize("style", [{}, {"layout_id": ""}, {"layout_id": 4}])
def test_a_style_without_an_id_is_refused(style: dict) -> None:
    with pytest.raises(door().LayoutError, match="layout_id: required"):
        StyleReader(style)


def test_the_recording_view_counts_only_consumed_leaves() -> None:
    layout = door().load_layout("classic")
    reader = StyleReader(layout)
    view = reader.recorded()

    tables = view["tables"]
    assert "stripe" in tables and "nope" not in tables
    assert set(iter(tables)) == set(layout["tables"])
    assert len(tables) == len(layout["tables"])
    tables["stripe"]  # consumed by the stylesheet
    tables["units"]  # read, but left to a later stage by the registry
    assert reader.paths == {"tables.stripe"}


def test_the_recording_view_refuses_a_missing_key_by_its_path() -> None:
    reader = StyleReader(STYLE)

    with pytest.raises(door().LayoutError, match="a.b.zzz"):
        reader.recorded()["a"]["b"]["zzz"]
