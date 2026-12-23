"""Layout decorations drawn as HTML and SVG (REQ-X12, REQ-X15).

epy_docs resolves every declared decoration to engine-neutral shapes in
millimetres (``resolve_decorations``): the same strokes, the same
hand-drawn wobble, the same colours that its own engine prints through
TikZ. This module only draws them. Lines, polygons and circles become one
SVG per run of shapes; text becomes an absolutely positioned block that
takes its family, weight and size from the stylesheet variables, so a
decoration is set in the layout's own fonts and never in a system face.
Draw order is the order of the shapes, bottom first.

Tokens in a text (``{title}``, ``{page}``...) are filled from the
caller's fields. A token with no field is refused by name: a decoration
never prints an empty hole, and the caller decides what an absent value
means before it asks for the drawing.

A flow format (a magazine) carries two more drawings that its identity may
declare under ``decorations.flow``: the opening page art and the art of
every page (``folio``). The identity door merges them into the composed
style; ``draw_flow_art`` draws them from there, one part and one page at a
time, and reports the declared decorations this engine does not draw.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from typing import Any

from epy_export._core._styles._css import num
from epy_export._core._styles._door import (
    decoration_error,
    door,
    resolve_decorations,
    resolve_folio,
    resolve_opening,
)
from epy_export._core._styles._fonts import space_advance_em
from epy_export._core._styles._glyphs import wrap_companion_text
from epy_export._core._styles._reader import StyleReader
from epy_export._core._styles._registry import Undrawn, undrawn

__all__ = [
    "FLOW_PARTS",
    "FlowArt",
    "draw_decoration",
    "draw_flow_art",
    "fitted_canvas",
    "section_break_canvas",
]

TOKEN = re.compile(r"\{([a-z_]+)\}")
POINT_IN_MM = 25.4 / 72
"""Millimetres in one typographic point (1 in = 25.4 mm = 72 pt)."""
FLEX_ALIGN = {
    "left": "flex-start",
    "center": "center",
    "right": "flex-end",
}
ANCHOR_SHARE = {"left": 0.0, "center": 0.5, "right": 1.0}
"""Where the anchor sits along a text block, as a share of its width."""


def section_break_canvas(
    layout: Mapping[str, Any], text_width_mm: float
) -> tuple[float, float]:
    """Return the canvas of the section break: the text width by its strip.

    Args:
        layout: A validated layout or composed style.
        text_width_mm: The width of the text block the strip spans.

    Returns:
        ``(width, height)`` in millimetres.
    """
    height = StyleReader(layout).number("decorations.section_break.height_mm")
    return (text_width_mm, height)


def fitted_canvas(layout: Mapping[str, Any], name: str) -> tuple[float, float]:
    """Return the reference size of the fitted shape ``name``.

    The caller scales the drawing to the real box it sets the shape in.

    Args:
        layout: A validated layout or composed style.
        name: A key of ``decorations.fitted`` (``mark_note``...).

    Returns:
        ``(width, height)`` in millimetres.

    Raises:
        LayoutError: Naming the path, when the layout has no such shape.
    """
    reader = StyleReader(layout)
    return (
        reader.number(f"decorations.fitted.{name}.w_mm"),
        reader.number(f"decorations.fitted.{name}.h_mm"),
    )


def _hex(rgb: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _points(points: Any) -> str:
    return " ".join(f"{num(x)},{num(y)}" for x, y in points)


def _pen(stroke: Any) -> str:
    if stroke is None:
        return 'stroke="none"'
    dash = (
        f' stroke-dasharray="{" ".join(num(d) for d in stroke.dash_mm)}"'
        if stroke.dash_mm
        else ""
    )
    return (
        f'stroke="{_hex(stroke.rgb)}" '
        f'stroke-width="{num(stroke.width_pt * POINT_IN_MM)}" '
        f'stroke-linecap="round" stroke-linejoin="round"{dash}'
    )


def _fill(rgb: Any) -> str:
    return 'fill="none"' if rgb is None else f'fill="{_hex(rgb)}"'


def _shape(item: Any) -> str:
    classes = door()
    if isinstance(item, classes.Polyline):
        return (
            f'<polyline points="{_points(item.points)}" fill="none" '
            f"{_pen(item.stroke)}/>"
        )
    if isinstance(item, classes.Polygon):
        return (
            f'<polygon points="{_points(item.points)}" {_fill(item.fill)} '
            f"{_pen(item.stroke)}/>"
        )
    return (
        f'<circle cx="{num(item.center[0])}" cy="{num(item.center[1])}" '
        f'r="{num(item.radius_mm)}" {_fill(item.fill)} {_pen(item.stroke)}/>'
    )


def _svg(shapes: list[Any], canvas_mm: tuple[float, float]) -> str:
    width, height = canvas_mm
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" '
        f'viewBox="0 0 {num(width)} {num(height)}" '
        f'width="{num(width)}mm" height="{num(height)}mm" '
        'style="position:absolute;left:0;top:0;overflow:visible">'
        + "".join(_shape(item) for item in shapes)
        + "</svg>"
    )


def _filled(text: str, fields: Mapping[str, str], area: str) -> str:
    """Return ``text`` with every ``{token}`` replaced by its field."""
    out: list[str] = []
    cursor = 0
    for match in TOKEN.finditer(text):
        name = match.group(1)
        if name not in fields:
            raise decoration_error(
                f"decorations.{area}: the text token {{{name}}} has no "
                f"field; the caller gave {sorted(fields)}"
            )
        out.append(text[cursor : match.start()])
        out.append(fields[name])
        cursor = match.end()
    out.append(text[cursor:])
    return "".join(out)


def _text(item: Any, fonts: Any, fields: Mapping[str, str], area: str) -> str:
    key = item.font.replace("_", "-")
    width = item.width_mm
    share = ANCHOR_SHARE[item.align]
    declarations: list[tuple[str, str]] = [
        ("position", "absolute"),
        ("top", f"{num(item.at[1])}mm"),
        ("margin", "0"),
        ("font-family", f"var(--epy-font-{key})"),
        ("font-weight", f"var(--epy-weight-{key})"),
        ("font-size", f"{num(item.size_pt)}pt"),
        ("line-height", num(item.leading)),
        ("color", _hex(item.rgb)),
    ]
    if width:
        declarations += [
            ("left", f"{num(item.at[0] - share * width)}mm"),
            ("width", f"{num(width)}mm"),
            ("text-align", item.align),
            ("transform-origin", f"{num(share * width)}mm 0"),
        ]
    else:
        declarations += [
            ("left", f"{num(item.at[0])}mm"),
            ("width", "0"),
            ("display", "flex"),
            ("justify-content", FLEX_ALIGN[item.align]),
            ("white-space", "nowrap"),
            ("transform-origin", "0 0"),
        ]
    if item.case == "upper":
        declarations.append(("text-transform", "uppercase"))
    if item.letter_space:
        spacing = num(item.letter_space / 100)
        declarations.append(("letter-spacing", f"{spacing}em"))
    if item.word_space_em:
        regular = fonts.roles[item.font].faces["regular"]
        extra = item.word_space_em - space_advance_em(regular)
        declarations.append(("word-spacing", f"{num(extra)}em"))
    if item.rotate_deg:
        turn = num(-item.rotate_deg)
        declarations.append(("transform", f"rotate({turn}deg)"))
    html, _ = wrap_companion_text(
        _filled(item.text, fields, area), fonts, item.font
    )
    style = ";".join(f"{prop}:{value}" for prop, value in declarations)
    return f'<div style="{style}">{html}</div>'


def draw_decoration(
    layout: Mapping[str, Any],
    area: str,
    canvas_mm: tuple[float, float],
    language: str,
    fonts: Any,
    fields: Mapping[str, str],
    *,
    cycle_index: int = 0,
    variant: str | None = None,
) -> str:
    """Draw one decoration area of a layout as an HTML fragment.

    Args:
        layout: A validated layout or composed style.
        area: ``cover``, ``chapter_opener``, ``page``, ``section_break``
            or ``fitted``.
        canvas_mm: ``(width, height)`` of the surface in millimetres: the
            sheet, the strip from ``section_break_canvas``, or the
            reference size of the fitted shape.
        language: ``es`` or ``en``; picks the text versions.
        fonts: The resolved fonts of ``layout`` (``resolve_style_fonts``).
        fields: Values of the tokens a text carries (``title``, ``page``,
            ``offer_number``...). A primitive gated on a document field
            is drawn only when its field is non-empty.
        cycle_index: Zero-based chapter or page turn.
        variant: The fitted shape to draw (``area="fitted"`` only).

    Returns:
        A ``div`` of the canvas size holding the shapes, bottom first.

    Raises:
        DecorationError: On an unknown area, shape or colour, or a text
            token the fields do not carry.
        MissingGlyphError: Naming the character and the role, when no
            font of the layout can draw it.
    """
    shapes = resolve_decorations(
        layout, area, canvas_mm, language, cycle_index, variant, fields
    )
    return _compose(shapes, area, canvas_mm, fonts, fields, variant)


def _compose(
    shapes: tuple[Any, ...],
    area: str,
    canvas_mm: tuple[float, float],
    fonts: Any,
    fields: Mapping[str, str],
    variant: str | None,
    marks: str = "",
) -> str:
    """Return the ``div`` that holds resolved ``shapes``, bottom first.

    ``marks`` names the declared decorations that were not drawn.
    """
    classes = door()
    parts: list[str] = []
    run: list[Any] = []
    for item in shapes:
        if isinstance(item, classes.Text):
            if run:
                parts.append(_svg(run, canvas_mm))
                run = []
            parts.append(_text(item, fonts, fields, area))
        else:
            run.append(item)
    if run:
        parts.append(_svg(run, canvas_mm))
    width, height = canvas_mm
    extra = f" epy-fitted-{variant}" if variant else ""
    undrawn_attr = f' data-epy-undrawn="{marks}"' if marks else ""
    return (
        f'<div class="epy-decoration epy-decoration-{area}{extra}"'
        f"{undrawn_attr} "
        f'style="position:relative;width:{num(width)}mm;'
        f'height:{num(height)}mm">' + "".join(parts) + "</div>"
    )


def _opening(
    style: Mapping[str, Any],
    canvas_mm: tuple[float, float],
    language: str,
    page_index: int,
) -> tuple[Any, ...]:
    return resolve_opening(style, canvas_mm, language)


def _folio(
    style: Mapping[str, Any],
    canvas_mm: tuple[float, float],
    language: str,
    page_index: int,
) -> tuple[Any, ...]:
    return resolve_folio(style, canvas_mm, language, page_index)


FLOW_PARTS: Mapping[
    str,
    Callable[
        [Mapping[str, Any], tuple[float, float], str, int], tuple[Any, ...]
    ],
] = {"opening": _opening, "folio": _folio}
"""The drawings of a flow format, by name.

Each takes ``(style, canvas_mm, language, page_index)`` and returns the
resolved shapes. A drawing that turns page by page (columns that change,
shapes that bleed, a tilted quote) is one more entry here; the drawer and
the report of what was not drawn stay as they are.
"""


@dataclass(frozen=True)
class FlowArt:
    """One drawing of a flow format and what its identity declared undrawn.

    Attributes:
        html: The ``div`` of the drawing (``epy-flow-<part>``). It names
            the declared decorations this engine did not draw in its
            ``data-epy-undrawn`` attribute.
        undrawn: Every declared decoration this engine did not draw, with
            the reason and the stage that will draw it.
    """

    html: str
    undrawn: tuple[Undrawn, ...]


def draw_flow_art(
    style: Mapping[str, Any],
    part: str,
    canvas_mm: tuple[float, float],
    language: str,
    fonts: Any,
    fields: Mapping[str, str],
    *,
    page_index: int = 0,
) -> FlowArt:
    """Draw the opening or per-page art of a flow format.

    Args:
        style: The composed style of an identity and a flow format
            (``compose_style``): the identity's ``decorations.flow`` art
            is already merged into its composition.
        part: A key of ``FLOW_PARTS`` (``opening`` or ``folio``).
        canvas_mm: ``(width, height)`` of the sheet in millimetres.
        language: ``es`` or ``en``; picks the text versions.
        fonts: The resolved fonts of ``style`` (``resolve_style_fonts``).
        fields: Values of the text tokens (``title``, ``page``,
            ``section``, ``short_title``...).
        page_index: Zero-based page, for art that changes page by page.

    Returns:
        The drawing and the declared decorations that were not drawn.

    Raises:
        DecorationError: On an unknown part, or a text token the fields do
            not carry.
        CompositionError: When ``style`` is not a flow composition.
    """
    if part not in FLOW_PARTS:
        raise decoration_error(
            f"flow art: part {part!r} is not one of {sorted(FLOW_PARTS)}"
        )
    shapes = FLOW_PARTS[part](style, canvas_mm, language, page_index)
    missed = undrawn(style)
    marks = " ".join(item.path for item in missed)
    html = _compose(
        shapes, f"flow-{part}", canvas_mm, fonts, fields, None, marks
    )
    return FlowArt(html, missed)
