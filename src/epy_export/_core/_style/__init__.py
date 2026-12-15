"""Layout to CSS: the style core of engine X.

The layout and its fonts are read only through the identity door of
epy_docs (``epy_docs.epy_suite_connect``); nothing here reads epy_docs'
files or carries a copy of a layout, a font or a bibliography style.
"""

from __future__ import annotations

from epy_export._core._style._decorations import (
    draw_decoration,
    fitted_canvas,
    section_break_canvas,
)
from epy_export._core._style._fonts import (
    FontFace,
    font_face_css,
    font_faces,
    resolve_style_fonts,
)
from epy_export._core._style._glyphs import (
    wrap_companion_html,
    wrap_companion_text,
)
from epy_export._core._style._identity_css import StyleError, identity_css
from epy_export._core._style._reader import StyleReader
from epy_export._core._style._registry import (
    Entry,
    Registry,
    consumed_paths,
    leaf_paths,
    registry,
    rhythm,
)
from epy_export._core._style._sheet import StyleSheet, compile_style

__all__ = [
    "Entry",
    "FontFace",
    "Registry",
    "StyleError",
    "StyleReader",
    "StyleSheet",
    "compile_style",
    "consumed_paths",
    "draw_decoration",
    "fitted_canvas",
    "font_face_css",
    "font_faces",
    "identity_css",
    "leaf_paths",
    "registry",
    "resolve_style_fonts",
    "rhythm",
    "section_break_canvas",
    "wrap_companion_html",
    "wrap_companion_text",
]
