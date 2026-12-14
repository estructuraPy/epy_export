"""The one door to the layout identity, reached by name at call time.

epy_docs owns the layouts, the font catalog and the glyph tables, and
publishes them through ``epy_docs.epy_suite_connect``. This module is the
only place in the style core that names that door, so every other module
asks for an identity object here and none imports epy_docs. The import is
deferred to the call: a machine without epy_docs still loads this library
and is told what it lost, by name.
"""

from __future__ import annotations

from collections.abc import Mapping
from types import ModuleType
from typing import Any

from epy_export._core._backends import load_backend

__all__ = [
    "DOOR",
    "asset_error",
    "decoration_error",
    "door",
    "layout_error",
    "list_layout_ids",
    "load_layout",
    "plan_glyphs",
    "resolve_decorations",
    "resolve_fonts",
]

DOOR = "epy_docs.epy_suite_connect"


def door() -> ModuleType:
    """Return the identity door, or raise naming what is missing."""
    return load_backend(
        DOOR, why="read the layout identity (layouts and fonts)"
    )


def layout_error(message: str) -> Exception:
    """Build the identity door's ``LayoutError`` for ``message``."""
    return door().LayoutError(message)


def asset_error(message: str) -> Exception:
    """Build the identity door's ``AssetError`` for ``message``."""
    return door().AssetError(message)


def decoration_error(message: str) -> Exception:
    """Build the identity door's ``DecorationError`` for ``message``."""
    return door().DecorationError(message)


def list_layout_ids() -> list[str]:
    """Return the ids of the layouts the door publishes."""
    return door().list_layout_ids()


def load_layout(layout_id: str) -> Mapping[str, Any]:
    """Load one validated, frozen layout by id."""
    return door().load_layout(layout_id)


def resolve_fonts(layout: Mapping[str, Any]) -> Any:
    """Resolve every font role of ``layout`` to catalog files."""
    return door().resolve_fonts(layout)


def resolve_decorations(
    layout: Mapping[str, Any],
    area: str,
    canvas_mm: tuple[float, float],
    language: str,
    cycle_index: int,
    variant: str | None,
    metadata: Mapping[str, str],
) -> tuple[Any, ...]:
    """Resolve one decoration area of ``layout`` to shapes in millimetres."""
    return door().resolve_decorations(
        layout,
        area,
        canvas_mm,
        language,
        cycle_index,
        variant=variant,
        metadata=metadata,
    )


def plan_glyphs(text: str, fonts: Any, role: str) -> Any:
    """Split ``text`` into runs by what the role's font can draw."""
    return door().plan_glyphs(text, fonts, role)
