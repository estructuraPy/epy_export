"""The one door to the layout identity, reached by name at call time.

epy_docs owns the layouts, the font catalog and the glyph tables, and
publishes them through ``epy_docs.epy_suite_connect``. This module is the
only place in the style core that names that door, so every other module
asks for an identity object here and none imports epy_docs. The import is
deferred to the call: a machine without epy_docs still loads this library
and is told what it lost, by name.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from types import ModuleType
from typing import Any

from epy_export._core._backends import load_backend

__all__ = [
    "DOOR",
    "asset_error",
    "decoration_error",
    "door",
    "layout_error",
    "list_document_profile_ids",
    "list_layout_ids",
    "load_document_profile",
    "load_layout",
    "panel_grid",
    "plan_glyphs",
    "resolve_decorations",
    "resolve_folio",
    "resolve_fonts",
    "resolve_opening",
    "role_rgb",
    "caption_spec",
    "compose_style",
    "document_profile_display_name",
    "document_types",
    "layout_display_name",
    "page_size_mm",
    "column_rects",
    "header_footer_spec",
    "header_footer_text",
    "label",
    "pagination_spec",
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


def role_rgb(layout: Mapping[str, Any], role: str) -> tuple[int, int, int]:
    """Return the RGB triple of one palette colour role of ``layout``."""
    return door().role_rgb(layout, role)


def document_types() -> tuple[str, ...]:
    """Return the document types the writer publishes, in its order.

    epy_docs lists them on its package (``available_document_types``), not
    on ``epy_suite_connect``; the call is deferred like the door itself.
    """
    writer = load_backend(
        "epy_docs", why="list the document types the writer publishes"
    )
    return tuple(writer.available_document_types())


def list_document_profile_ids() -> list[str]:
    """Return the ids of the document profiles (page formats) published."""
    return door().list_document_profile_ids()


def load_document_profile(profile_id: str) -> Mapping[str, Any]:
    """Load one validated, frozen document profile by id."""
    return door().load_document_profile(profile_id)


def compose_style(
    layout: Mapping[str, Any], profile: Mapping[str, Any]
) -> Mapping[str, Any]:
    """Return the effective style: ``layout`` with ``profile`` applied."""
    return door().compose_style(layout, profile)


def panel_grid(
    style: Mapping[str, Any], kinds: Sequence[str], text_width_mm: float
) -> tuple[Any, ...]:
    """Place one panel per entry of ``kinds`` across ``text_width_mm``."""
    return door().panel_grid(style, kinds, text_width_mm)


def column_rects(
    style: Mapping[str, Any], index: int, text_size_mm: tuple[float, float]
) -> tuple[tuple[float, float, float, float], ...]:
    """Return the ``(x, y, w, h)`` of each column of flow section ``index``."""
    return door().column_rects(style, index, text_size_mm)


def layout_display_name(layout_id: str, language: str) -> str:
    """Return the name of an identity in ``language`` (``es`` or ``en``)."""
    return str(door().layout_display_name(layout_id, language))


def document_profile_display_name(profile_id: str, language: str) -> str:
    """Return the name of a page format in ``language`` (``es`` or ``en``)."""
    return str(door().document_profile_display_name(profile_id, language))


def page_size_mm(style: Mapping[str, Any]) -> tuple[float, float]:
    """Return the sheet ``(width, height)`` in millimetres of a style."""
    width, height = door().page_size_mm(style)
    return (float(width), float(height))


def resolve_opening(
    style: Mapping[str, Any], canvas_mm: tuple[float, float], language: str
) -> tuple[Any, ...]:
    """Resolve the opening page art of a composed flow style to shapes."""
    return door().resolve_opening(style, canvas_mm, language)


def resolve_folio(
    style: Mapping[str, Any],
    canvas_mm: tuple[float, float],
    language: str,
    page_index: int,
) -> tuple[Any, ...]:
    """Resolve the per-page art of a composed style for page ``page_index``."""
    return door().resolve_folio(style, canvas_mm, language, page_index)


def caption_spec(style: Mapping[str, Any], kind: str, language: str) -> Any:
    """Return the caption treatment of ``kind`` (``figure`` or ``table``)."""
    return door().caption_spec(style, kind, language)


def table_spec(style: Mapping[str, Any]) -> Any:
    """Return the resolved table style of an identity."""
    return door().table_spec(style)


def callout_look(style: Mapping[str, Any], kind: str) -> Any:
    """Return how one callout kind is drawn, with no words."""
    return door().callout_look(style, kind)


def header_footer_spec(style: Mapping[str, Any]) -> Any:
    """Return the running header and footer of a composed style."""
    return door().header_footer_spec(style)


def header_footer_text(
    style: Mapping[str, Any],
    token: str,
    fields: Mapping[str, str],
    language: str,
    page: int,
    pages: int,
) -> str:
    """Return the text one header or footer slot token resolves to."""
    return str(
        door().header_footer_text(style, token, fields, language, page, pages)
    )


def label(key: str, language: str) -> str:
    """Return one translated label of the owner's catalogue."""
    return str(door().label(key, language))


def pagination_spec(style: Mapping[str, Any]) -> Any:
    """Return the sheet, margins and page-break policy of a composed style."""
    return door().pagination_spec(style)
