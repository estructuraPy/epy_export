"""Font roles to ``@font-face`` rules (REQ-X5): one face per catalog style.

The files come from the identity door's font resolution, which verifies
each against the catalog's sha256, so a face never points at a file the
catalog did not vouch for. A style the asset does not publish is declared
with the regular file and flagged ``reused``: the browser is never left to
synthesise a bold or an italic of its own.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from epy_export._core._backends import load_backend
from epy_export._core._styles._door import asset_error, resolve_fonts

__all__ = [
    "FACE_STYLES",
    "FontFace",
    "font_face_css",
    "font_faces",
    "font_has_feature",
    "resolve_style_fonts",
    "space_advance_em",
]

FACE_STYLES: Mapping[str, tuple[int, str]] = {
    "regular": (400, "normal"),
    "bold": (700, "normal"),
    "italic": (400, "italic"),
    "bold_italic": (700, "italic"),
    "math": (400, "normal"),
}
"""Catalog style name -> CSS ``font-weight`` and ``font-style``."""

_FORMATS = {".otf": "opentype", ".ttf": "truetype"}


@dataclass(frozen=True)
class FontFace:
    """One ``@font-face``: a family, a weight and slant, and the file."""

    asset_id: str
    family: str
    style: str
    weight: int
    slant: str
    path: Path
    reused: bool


def resolve_style_fonts(style: Mapping[str, Any]) -> Any:
    """Resolve the font roles of ``style`` through the identity door."""
    return resolve_fonts(style)


def font_faces(fonts: Any) -> tuple[FontFace, ...]:
    """Return one face per style of each asset the roles and companion use."""
    used = [*fonts.roles.values()]
    if fonts.companion is not None:
        used.append(fonts.companion)
    seen: set[str] = set()
    faces: list[FontFace] = []
    for font in used:
        if font.asset_id in seen:
            continue
        seen.add(font.asset_id)
        for name, path in font.faces.items():
            weight, slant = FACE_STYLES[name]
            faces.append(
                FontFace(
                    asset_id=font.asset_id,
                    family=font.family,
                    style=name,
                    weight=weight,
                    slant=slant,
                    path=path,
                    reused=name in font.reused_styles,
                )
            )
    return tuple(faces)


def font_face_css(face: FontFace) -> str:
    """Return the ``@font-face`` rule of one face.

    Raises:
        AssetError: When the file has no CSS font format this engine knows.
    """
    kind = _FORMATS.get(face.path.suffix.lower())
    if kind is None:
        raise asset_error(
            f"font {face.asset_id!r} style {face.style!r}: file "
            f"{face.path.name!r} has no known CSS font format "
            f"(known suffixes: {sorted(_FORMATS)})"
        )
    return (
        "@font-face {\n"
        f'  font-family: "{face.family}";\n'
        f"  font-weight: {face.weight};\n"
        f"  font-style: {face.slant};\n"
        f'  src: url("{face.path.resolve().as_uri()}") format("{kind}");\n'
        "}"
    )


@lru_cache(maxsize=64)
def font_has_feature(font_file: Path, tag: str) -> bool:
    """Whether the GSUB table of ``font_file`` offers the feature ``tag``."""
    ttlib = load_backend(
        "fontTools.ttLib", why="read the OpenType features of a font"
    )
    font = ttlib.TTFont(font_file, lazy=True)
    try:
        if "GSUB" not in font:
            return False
        records = font["GSUB"].table.FeatureList.FeatureRecord
        return any(record.FeatureTag == tag for record in records)
    finally:
        font.close()


@lru_cache(maxsize=64)
def space_advance_em(font_file: Path) -> float:
    """Return the advance of the space glyph of ``font_file`` in em.

    A layout asks for a word space as an absolute width; CSS only adds to
    the font's own, so the engine needs to know what the font starts from.

    Raises:
        AssetError: When the font has no space glyph.
    """
    ttlib = load_backend(
        "fontTools.ttLib", why="read the space advance of a font"
    )
    font = ttlib.TTFont(font_file, lazy=True)
    try:
        name = font.getBestCmap().get(0x20)
        if name is None:
            raise asset_error(
                f"font file {font_file.name!r} has no space glyph"
            )
        return float(font["hmtx"][name][0]) / float(font["head"].unitsPerEm)
    finally:
        font.close()
