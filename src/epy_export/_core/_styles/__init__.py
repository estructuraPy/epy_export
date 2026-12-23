"""Layout to CSS: the style core of engine X.

The layout and its fonts are read only through the identity door of
epy_docs (``epy_docs.epy_suite_connect``); nothing here reads epy_docs'
files or carries a copy of a layout, a font or a bibliography style.
"""

from __future__ import annotations

from epy_export._core._styles._big_number import (
    big_number_kinds,
    mark_big_numbers,
)
from epy_export._core._styles._decorations import (
    FlowArt,
    draw_decoration,
    draw_flow_art,
    fitted_canvas,
    section_break_canvas,
)
from epy_export._core._styles._fonts import (
    FontFace,
    font_face_css,
    font_faces,
    resolve_style_fonts,
)
from epy_export._core._styles._glyphs import (
    wrap_companion_html,
    wrap_companion_text,
)
from epy_export._core._styles._identity_css import (
    StyleError,
    identity_css,
    identity_css_parts,
)
from epy_export._core._styles._reader import StyleReader
from epy_export._core._styles._registry import (
    Entry,
    Registry,
    Undrawn,
    consumed_paths,
    leaf_paths,
    registry,
    rhythm,
    undrawn,
)
from epy_export._core._styles._sheet import StyleSheet, compile_style

__all__ = [
    "Entry",
    "FlowArt",
    "FontFace",
    "Registry",
    "StyleError",
    "StyleReader",
    "StyleSheet",
    "Undrawn",
    "big_number_kinds",
    "compile_style",
    "consumed_paths",
    "draw_decoration",
    "draw_flow_art",
    "fitted_canvas",
    "font_face_css",
    "font_faces",
    "identity_css",
    "identity_css_parts",
    "leaf_paths",
    "mark_big_numbers",
    "registry",
    "resolve_style_fonts",
    "rhythm",
    "section_break_canvas",
    "undrawn",
    "wrap_companion_html",
    "wrap_companion_text",
]
