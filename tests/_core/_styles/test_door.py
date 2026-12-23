"""The identity door: reached by name, and loud when it is not there."""

from __future__ import annotations

from typing import Any

import pytest

from epy_export._core._backends import BackendUnavailableError
from epy_export._core._styles import _door

from ._support import LAYOUT_IDS


def test_the_door_is_the_epy_docs_identity_door() -> None:
    assert _door.door().__name__ == "epy_docs.epy_suite_connect"


def test_the_door_publishes_exactly_the_nine_layouts() -> None:
    assert tuple(_door.list_layout_ids()) == LAYOUT_IDS


def test_a_loaded_layout_is_frozen_and_carries_its_id() -> None:
    layout = _door.load_layout("corporate")
    mutable: Any = layout

    assert layout["layout_id"] == "corporate"
    with pytest.raises(TypeError):
        mutable["layout_id"] = "other"


def test_an_unknown_layout_is_refused_by_the_door() -> None:
    with pytest.raises(_door.door().LayoutError, match="nope"):
        _door.load_layout("nope")


@pytest.mark.parametrize(
    ("factory", "name"),
    [
        (_door.layout_error, "LayoutError"),
        (_door.asset_error, "AssetError"),
        (_door.decoration_error, "DecorationError"),
    ],
)
def test_the_errors_are_the_doors_own_types(factory, name: str) -> None:
    error = factory("the message")

    assert type(error) is getattr(_door.door(), name)
    assert str(error) == "the message"


def test_the_door_resolves_fonts_and_plans_glyphs() -> None:
    fonts = _door.resolve_fonts(_door.load_layout("minimal"))

    plan = _door.plan_glyphs("abc", fonts, "body")

    assert fonts.layout_id == "minimal"
    assert [run.text for run in plan.runs] == ["abc"]


def test_an_absent_door_names_what_the_reader_lost(monkeypatch) -> None:
    monkeypatch.setattr(_door, "DOOR", "epy_docs_absent.epy_suite_connect")

    with pytest.raises(BackendUnavailableError, match="layout identity"):
        _door.door()


def test_the_door_resolves_decorations_with_its_own_shapes() -> None:
    layout = _door.load_layout("handwritten")

    shapes = _door.resolve_decorations(
        layout, "cover", (215.9, 279.4), "es", 0, None, {}
    )

    assert shapes
    kinds = {type(shape).__name__ for shape in shapes}
    assert kinds <= {"Polyline", "Polygon", "Circle", "Text"}
    assert "Text" in kinds


def test_a_decoration_the_layout_does_not_declare_is_refused_by_the_door() -> (
    None
):
    layout = _door.load_layout("handwritten")

    with pytest.raises(_door.door().DecorationError, match="unknown fitted"):
        _door.resolve_decorations(
            layout, "fitted", (5.0, 5.0), "es", 0, "no_such_shape", {}
        )


def test_the_document_types_are_the_ones_the_writer_publishes() -> None:
    import epy_docs

    assert _door.document_types() == tuple(epy_docs.available_document_types())
    assert {"report", "paper", "book", "notebook"} <= set(
        _door.document_types()
    )
