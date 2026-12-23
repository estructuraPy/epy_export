"""One stylesheet from one layout: faces, roles, scale, headings, links.

``compile_style`` is a pure function of a validated layout (or, once the
profiles exist, the composed style), the profile's uniform type-scale
factor and the resolved fonts. It reads the layout through a recording
reader, refuses a key the registry does not know, and refuses a key the
registry says it consumes but it did not read, so the registry file and the
code cannot drift apart.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from epy_export._core._styles._css import (
    Declarations,
    rule,
    var_name,
)
from epy_export._core._styles._door import layout_error
from epy_export._core._styles._fonts import (
    FontFace,
    font_face_css,
    font_faces,
)
from epy_export._core._styles._glyphs import COMPANION_CLASS
from epy_export._core._styles._headings import heading_rules
from epy_export._core._styles._reader import StyleReader
from epy_export._core._styles._registry import consumed_paths
from epy_export._core._styles._scale import (
    BODY_ALIGN,
    paragraph_rules,
    scale_variables,
)
from epy_export._core._styles._structure import callout_rules, table_rules

__all__ = ["StyleSheet", "compile_style"]

WEIGHT = {"regular": 400, "bold": 700}
FIGURES = {"tabular": "tabular-nums"}
POLICIES = {"substitute_and_report": "substitute_and_report"}
ROLE_SELECTORS = {
    "caption": "figcaption, caption",
    "table": "table, th, td",
    "code": "pre, code, kbd, samp",
    "math": "math",
}
"""Roles whose elements take the role font directly. ``body`` and
``heading`` have their own rules; ``header_footer`` is set in the page
margin boxes by the paged presenter, which reads its variables."""
BODY_ROLES = ("body", "table", "caption", "code", "math")
"""Roles whose elements take the role font directly."""
TEXT_SCALES = frozenset({"caption", "table", "code"})
"""Roles that also take their size and leading from the type scale."""
FONT_ROLES = (
    "body",
    "heading",
    "table",
    "caption",
    "header_footer",
    "code",
    "math",
)
"""Font roles the rules refer to by variable; each is required."""
SCALE_ROLES = ("body", "h1", "h2", "h3", "h4", "caption", "table", "code")
"""Type-scale roles the rules refer to by variable; each is required."""


@dataclass(frozen=True)
class StyleSheet:
    """A compiled stylesheet and what it was built from."""

    layout_id: str
    css: str
    faces: tuple[FontFace, ...]
    consumed: frozenset[str]

    @property
    def reused(self) -> tuple[tuple[str, str], ...]:
        """The ``(asset_id, style)`` pairs declared with the regular file."""
        return tuple((f.asset_id, f.style) for f in self.faces if f.reused)


def _font_variables(reader: StyleReader, fonts: Any) -> Declarations:
    """Check the resolved fonts against the layout; return role variables."""
    if fonts.layout_id != reader.layout_id:
        raise layout_error(
            f"layout {reader.layout_id!r}: the fonts were resolved for "
            f"layout {fonts.layout_id!r}"
        )
    declarations: list[tuple[str, str]] = []
    declared = reader.children("fonts")
    for role in FONT_ROLES:
        reader.get(f"fonts.{role}")
    for role in SCALE_ROLES:
        reader.get(f"type_scale.{role}")
    if (fonts.companion is None) == ("missing_glyphs" in declared):
        raise layout_error(
            f"layout {reader.layout_id!r}: fonts.missing_glyphs: the layout "
            "and the resolved fonts disagree about a companion font"
        )
    for role in declared:
        path = f"fonts.{role}"
        asset = reader.get(f"{path}.asset_id")
        if role == "missing_glyphs":
            reader.choice(f"{path}.policy", POLICIES)
            font = fonts.companion
            name = "companion"
        else:
            font = fonts.roles.get(role)
            name = role
            weight = reader.choice(f"{path}.weight", WEIGHT)
            declarations.append((var_name("weight", role), str(weight)))
            figures = reader.maybe(f"{path}.figures")
            if figures is not None:
                declarations.append(
                    (
                        var_name("numeric", role),
                        reader.choice(f"{path}.figures", FIGURES),
                    )
                )
        if font is None or font.asset_id != asset:
            raise layout_error(
                f"layout {reader.layout_id!r}: {path}.asset_id: {asset!r} "
                "does not match the resolved fonts"
            )
        declarations.append((var_name("font", name), f'"{font.family}"'))
    return declarations


def _palette_variables(reader: StyleReader) -> Declarations:
    declarations: list[tuple[str, str]] = []
    for role in reader.children("palette"):
        value = reader.get(f"palette.{role}")
        if role == "series":
            declarations += [
                (f"--epy-series-{index}", _hex(colour))
                for index, colour in enumerate(value)
            ]
        else:
            declarations.append((var_name("", role), _hex(value)))
    return declarations


def _hex(rgb: Any) -> str:
    return "#{:02X}{:02X}{:02X}".format(*(int(c) for c in rgb))


def _role_rules(reader: StyleReader) -> list[tuple[str, Declarations]]:
    rules: list[tuple[str, Declarations]] = []
    for role in BODY_ROLES:
        key = role.replace("_", "-")
        declarations: list[tuple[str, str]] = [
            ("font-family", f"var(--epy-font-{key})"),
            ("font-weight", f"var(--epy-weight-{key})"),
            ("font-variant-numeric", f"var(--epy-numeric-{key}, normal)"),
        ]
        if role == "body":
            align = reader.choice("type_scale.body.align", BODY_ALIGN)
            declarations += [
                ("font-size", "var(--epy-size-body)"),
                ("line-height", "var(--epy-leading-body)"),
                ("color", reader.palette_var("ink")),
                ("text-align", align),
            ]
            selector = "body"
            if align == "justify":
                # Only whole lines are justified: a last line, or a line
                # that ends at a break, stays at the start.
                declarations.append(("text-align-last", "start"))
                # An inline code span does not break, so a justified line
                # holding one stretches its word gaps: such a paragraph is
                # set ragged-right instead.
                rules.append(
                    ("p:has(code), li:has(code)", [("text-align", "left")])
                )
        else:
            if role in TEXT_SCALES:
                declarations += [
                    ("font-size", f"var(--epy-size-{key})"),
                    ("line-height", f"var(--epy-leading-{key})"),
                ]
            if role == "code":
                declarations += [
                    ("background", reader.palette_var("code_fill")),
                    ("color", reader.palette_var("code_ink")),
                ]
            selector = ROLE_SELECTORS[role]
        rules.append((selector, declarations))
    return rules


CODE_NEVER_JUSTIFIED: tuple[str, Declarations] = (
    "pre, pre code",
    [("text-align", "left"), ("text-align-last", "left")],
)
"""Block code is never justified, whatever the body inherits: a print rule
of the engine written for every layout, not a choice a layout makes."""


def _code_block_rules(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Block code takes the code size and leading and, if asked, italics.

    A layout without ``code.block`` asks for no size, leading or slant;
    one that declares it must declare it whole. Every layout gets
    :data:`CODE_NEVER_JUSTIFIED`.
    """
    if reader.maybe("code.block") is None:
        return [CODE_NEVER_JUSTIFIED]
    if reader.get("code.block.use_type_scale") is not True:
        raise layout_error(
            f"layout {reader.layout_id!r}: code.block.use_type_scale: "
            "expected true (block code always takes the code type scale)"
        )
    italic = reader.boolean("code.block.italic")
    return [
        (
            "pre, pre code",
            [
                ("font-size", "var(--epy-size-code)"),
                ("line-height", "var(--epy-leading-code)"),
                ("font-style", "italic" if italic else "normal"),
                *CODE_NEVER_JUSTIFIED[1],
            ],
        )
    ]


def _opener_rules(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Colour the title of a chapter opener, when the layout says so."""
    colour = reader.get("decorations.chapter_opener.title_color")
    if colour == "none":
        return []
    return [
        (
            ".epy-chapter-opener h1",
            [("color", reader.palette_var(colour))],
        )
    ]


def compile_style(
    style: Mapping[str, Any], *, type_scale_factor: float, fonts: Any
) -> StyleSheet:
    """Translate one layout into a stylesheet.

    Args:
        style: A validated layout, or the composed style of a layout and a
            document profile.
        type_scale_factor: The uniform factor the profile applies to every
            size and space of ``type_scale`` (1.0 for a paged document).
        fonts: The resolved fonts of ``style``, from ``resolve_style_fonts``.

    Returns:
        The stylesheet, its font faces and the leaf paths it consumed.

    Raises:
        LayoutError: Naming the key path, when a key is missing, a value is
            not one the engine knows, a key is not in the registry or the
            fonts were resolved for another layout.
        AssetError: When a font file has no CSS format this engine knows.
    """
    reader = StyleReader(style)
    expected = consumed_paths(style)
    if type_scale_factor <= 0:
        raise layout_error(
            f"layout {reader.layout_id!r}: type_scale_factor: expected a "
            f"number above zero, got {type_scale_factor!r}"
        )
    font_vars = _font_variables(reader, fonts)
    root: list[tuple[str, str]] = [
        *_palette_variables(reader),
        *font_vars,
        *scale_variables(reader, type_scale_factor),
    ]
    page = _hex(reader.get("palette.page"))
    link = reader.palette_var("link")
    blocks: list[str] = [font_face_css(face) for face in font_faces(fonts)]
    blocks.append(rule(":root", root))
    blocks.append(rule("@page", [("background", page)]))
    blocks.append(
        rule("html, body", [("background", reader.palette_var("page"))])
    )
    blocks += [rule(sel, decl) for sel, decl in _role_rules(reader)]
    blocks += [
        rule(sel, decl)
        for sel, decl in paragraph_rules(reader, type_scale_factor)
    ]
    blocks.append(
        rule(
            "a, a:visited",
            [("color", link), ("text-decoration", "none")],
        )
    )
    blocks += [
        rule(sel, decl)
        for sel, decl in heading_rules(reader, type_scale_factor, fonts)
    ]
    blocks += [
        rule(sel, decl)
        for sel, decl in [
            *_code_block_rules(reader),
            *_opener_rules(reader),
            *table_rules(reader),
            *callout_rules(reader),
        ]
    ]
    if fonts.companion is not None:
        blocks.append(
            rule(
                f".{COMPANION_CLASS}",
                [("font-family", "var(--epy-font-companion)")],
            )
        )
    unread = expected - reader.paths
    if unread:
        raise layout_error(
            f"layout {reader.layout_id!r}: {sorted(unread)[0]}: key is "
            "registered as consumed but the translation did not read it"
        )
    return StyleSheet(
        reader.layout_id,
        "\n\n".join(blocks) + "\n",
        font_faces(fonts),
        reader.paths,
    )
