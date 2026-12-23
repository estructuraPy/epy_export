"""One stylesheet from an identity id and, optionally, a page format id.

This is the translation the applications used to copy: the faces, the
heading, table and callout treatment of an identity, and, when a page
format is named, its margins and the composition of its body (magazine
columns, drop cap and pull quote, comic panels, form margins). Both axes
are read through the identity door; this module holds no value of its own.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from epy_export._core._styles import _door
from epy_export._core._styles._appearance import AppearanceError, identity_ids
from epy_export._core._styles._composition import composition_rules
from epy_export._core._styles._css import rule
from epy_export._core._styles._fonts import resolve_style_fonts
from epy_export._core._styles._reader import StyleReader
from epy_export._core._styles._sheet import compile_style

__all__ = ["StyleError", "identity_css", "identity_css_parts"]


class StyleError(ValueError):
    """An identity or page format declares a value the stylesheet lacks."""


def _profile(format_id: str) -> Mapping[str, Any]:
    published = _door.list_document_profile_ids()
    if format_id not in published:
        raise AppearanceError(
            f"unknown format {format_id!r}; epy_docs publishes "
            f"{list(published)}"
        )
    return _door.load_document_profile(format_id)


def _numbered_as(
    layout: Mapping[str, Any], style: Mapping[str, Any]
) -> Mapping[str, Any]:
    """Return ``layout`` with the heading numbering the page format sets.

    A page format may declare ``headings.numbering`` (a magazine or a memo
    numbers no heading); the composed style carries the winner, and the
    stylesheet follows it. Every other key stays the identity's own.
    """
    return {
        **layout,
        "headings": {
            **layout["headings"],
            "numbering": style["headings"]["numbering"],
        },
    }


def identity_css_parts(
    identity_id: str, format_id: str | None = None
) -> tuple[str, str]:
    """Return the stylesheet of an identity split into structure and page.

    The structure is what the identity (and the heading numbering its page
    format declares) writes: faces, palette, type scale, headings, tables
    and callouts. The page is what the page format adds on top: margins
    and the composition of the body. A caller that embeds the sheet in a
    page of its own (a preview) scopes only the page part.

    Args:
        identity_id: A layout id, one of ``identity_ids()``.
        format_id: A document profile id (page format), or ``None`` for the
            identity alone, whose page part is empty.

    Returns:
        ``(structure, page)``; their concatenation is :func:`identity_css`.

    Raises:
        AppearanceError: When an id is not one epy_docs publishes.
        StyleError: Naming the key path, when the layout or the profile
            holds a value the translation does not know, or a font file
            has no CSS format.
    """
    published = identity_ids()
    if identity_id not in published:
        raise AppearanceError(
            f"unknown identity {identity_id!r}; epy_docs publishes "
            f"{list(published)}"
        )
    layout = _door.load_layout(identity_id)
    refused = (_door.door().LayoutError, _door.door().AssetError)
    try:
        fonts = resolve_style_fonts(layout)
        if format_id is None:
            return (
                compile_style(layout, type_scale_factor=1.0, fonts=fonts).css,
                "",
            )
        style = _door.compose_style(layout, _profile(format_id))
        sheet = compile_style(
            _numbered_as(layout, style), type_scale_factor=1.0, fonts=fonts
        )
        rules = composition_rules(StyleReader(style))
    except refused as error:
        raise StyleError(str(error)) from error
    return sheet.css, "\n".join(rule(sel, decl) for sel, decl in rules) + "\n"


def identity_css(identity_id: str, format_id: str | None = None) -> str:
    """Return the CSS of one identity, composed with a page format.

    Args:
        identity_id: A layout id, one of ``identity_ids()``.
        format_id: A document profile id (page format), or ``None`` for the
            identity alone.

    Returns:
        ``@font-face`` rules, the palette, type scale and role variables,
        the heading, table and callout treatment and, when ``format_id`` is
        given, the page margins and the composition of the body.

    Raises:
        AppearanceError: When an id is not one epy_docs publishes.
        StyleError: Naming the key path, when the layout or the profile
            holds a value the translation does not know, or a font file
            has no CSS format.
    """
    return "".join(identity_css_parts(identity_id, format_id))
