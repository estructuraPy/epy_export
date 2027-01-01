"""Find what crosses the page content area of a printed PDF.

The content area is the sheet less the margins of the layout. An element
passes when it lies inside that area, or entirely inside one margin band
(running header and footer, a margin column, a decoration). It overflows
when it leaves the sheet, or when it starts in one zone and ends in the
other: that is what a line, a table, a figure or an equation that is too
wide or too tall does. A picture or a shape that ends exactly on the edge
of the sheet is a declared bleed: an element that overflows runs past it.

Page art a layout draws past the sheet is tagged when it is composed, as an
optional content layer. Only the vector paths on such a layer are read by
their own rule: those on ``DECORATION_LAYER`` may reach as far past the sheet
as the caller says the layout declares, and those on ``FRAME_LAYER`` (panel
frames, hand drawn rules) as far past the content area. Text and pictures are
never exempt.
"""

from __future__ import annotations

import functools
from collections.abc import Callable, Collection, Iterator
from pathlib import Path
from typing import Any, NamedTuple

from epy_export._core._overflow_checks._model import (
    LayoutOverflowError,
    Overflow,
)

__all__ = [
    "DECORATION_LAYER",
    "FRAME_LAYER",
    "find_pdf_overflows",
    "require_pdf_fits",
]

DECORATION_LAYER = "epybleed"
"""Optional content layer that marks the page art of a layout."""
FRAME_LAYER = "epyframe"
"""Optional content layer that marks the art a layout draws around content."""

_MM_PER_PT = 25.4 / 72.0
_TOLERANCE_MM = 0.7
"""Measurement tolerance: a stroke's half width and a glyph's side bearing."""
_CAP_HEIGHT = 0.7
_DESCENT = 0.2
_DEEPEST = 0.35
"""Extent of a line as fractions of its size, from the baseline. A line is
first boxed generously (the font's ascender, ``_DEEPEST`` below); when that
box crosses its area the ink of the glyphs decides. A font with no outline
to read is taken as ``_CAP_HEIGHT`` above and ``_DESCENT`` below, because
the declared ascender box is taller than the ink and would report every
first line of a page."""
_ON_BASELINE = 0.05
"""Points a glyph origin may be off the baseline of its line."""
_EXCERPT = 60
_WHITE = 0.999

_Box = tuple[float, float, float, float]


class _Line(NamedTuple):
    """A line of text whose box is still to be measured by its ink."""

    origin: tuple[float, float]
    direction: tuple[float, float]
    size: float
    font_box: _Box
    unread: _Box
    """The box the line takes when no glyph of it has an outline."""


def _text_elements(
    page: Any, fitz: Any
) -> Iterator[tuple[str, str, _Box, _Line]]:
    """Yield every visible text span, including what lies off the sheet."""
    flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_LIGATURES
    for block in page.get_text("dict", flags=flags)["blocks"]:
        for line in block.get("lines", ()):
            direction = tuple(line["dir"])
            upright = abs(direction[1]) < 1e-3 and direction[0] > 0
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                x0, y0, x1, y1 = font_box = tuple(span["bbox"])
                size = span["size"]
                box = unread = font_box
                if upright:
                    baseline = span["origin"][1]
                    cap = baseline - _CAP_HEIGHT * size
                    box = (x0, min(y0, cap), x1, baseline + _DEEPEST * size)
                    unread = (x0, cap, x1, baseline + _DESCENT * size)
                yield (
                    "text",
                    text[:_EXCERPT],
                    box,
                    _Line(span["origin"], direction, size, font_box, unread),
                )


def _font_key(name: str) -> str:
    """Return a font name as the two lists of a page can be matched by."""
    return name.split("+")[-1].replace(" ", "").replace("-", "").casefold()


def _ink_reader(page: Any, fitz: Any) -> Callable[[_Line], _Box | None]:
    """Return the reader of the box of the ink of a line of text on ``page``.

    The reader returns ``(x0, y0, x1, y1)`` around the outlines the glyphs of
    a line really draw, in any writing direction, or ``None`` when no glyph
    of it has an outline to measure (a font that is not embedded). The fonts
    and the glyphs of the page are read once, when first asked for.
    """
    mupdf = fitz.mupdf
    identity = mupdf.FzMatrix()

    @functools.cache
    def glyphs() -> list[tuple[Any, float, tuple[float, float], int]]:
        fonts = {}
        for entry in page.get_fonts(full=True):
            buffer = page.parent.extract_font(entry[0])[3]
            if buffer:
                fonts[_font_key(entry[3])] = fitz.Font(fontbuffer=buffer)
        found = []
        for trace in page.get_texttrace():
            font = fonts.get(_font_key(trace["font"]))
            if font is not None:
                for _, glyph, origin, _ in trace["chars"]:
                    found.append((font, trace["size"], origin, glyph))
        return found

    def measured(line: _Line) -> _Box | None:
        (x, y), (along_x, along_y), size = (
            line.origin,
            line.direction,
            line.size,
        )
        x0, y0, x1, y1 = line.font_box
        across: list[float] = []
        down: list[float] = []
        for font, traced, origin, glyph in glyphs():
            off = (origin[1] - y) * along_x - (origin[0] - x) * along_y
            if abs(traced - size) > 0.01 or abs(off) > _ON_BASELINE:
                continue
            if not (
                x0 - 0.5 <= origin[0] <= x1 + 0.5
                and y0 - 0.5 <= origin[1] <= y1 + 0.5
            ):
                continue
            outline = mupdf.fz_outline_glyph(font.this, glyph, identity)
            path = outline.m_internal
            box = path and mupdf.ll_fz_bound_path(
                path, None, identity.internal()
            )
            if not box or box.y0 > box.y1:  # a space has no ink
                continue
            # The outline box is in ems with its ordinate upwards.
            for right in (box.x0, box.x1):
                for up in (box.y0, box.y1):
                    across.append(
                        origin[0] + size * (right * along_x + up * along_y)
                    )
                    down.append(
                        origin[1] + size * (right * along_y - up * along_x)
                    )
        if not across:
            return None
        return min(across), min(down), max(across), max(down)

    return measured


def _painted(path: dict[str, Any]) -> bool:
    """Whether a vector path leaves a mark on white paper."""
    stroked = "s" in path["type"] and path.get("stroke_opacity", 1) != 0
    fill = path.get("fill")
    filled = (
        "f" in path["type"]
        and path.get("fill_opacity", 1) != 0
        and fill is not None
        and min(fill) < _WHITE
    )
    return stroked or filled


def _paths(page: Any, fitz: Any) -> Iterator[tuple[dict[str, Any], Any]]:
    """Yield each painted vector path with the box of it that shows.

    A path inside a clipping region shows only where the two meet: the rays
    a panel cuts, or the data a plot cuts, leave no mark outside.
    """
    clips: list[tuple[int, Any]] = []
    # The raw form: a page of a book holds thousands of paths, and building
    # an object for each of their points took most of the check.
    for path in page.get_cdrawings(extended=True):
        level = path.get("level", 0)
        while clips and clips[-1][0] >= level:
            clips.pop()
        if path["type"] == "clip":
            scissor = fitz.Rect(path["scissor"])
            clips.append((level, scissor & clips[-1][1] if clips else scissor))
            continue
        if path["type"] == "group" or not _painted(path):
            continue
        box = fitz.Rect(path["rect"])
        if clips:
            clip = clips[-1][1]
            # ``&`` drops a rule, which has no area of its own.
            box = fitz.Rect(
                max(box.x0, clip.x0),
                max(box.y0, clip.y0),
                min(box.x1, clip.x1),
                min(box.y1, clip.y1),
            )
            if box.x0 > box.x1 or box.y0 > box.y1:
                continue
        yield path, box


def _elements(
    page: Any, fitz: Any
) -> Iterator[tuple[str, str, _Box, str, _Line | None]]:
    """Yield ``(kind, excerpt, box, layer, line)`` of everything on ``page``.

    ``line`` is the line of text whose box is still to be measured, and
    ``None`` for everything else.
    """
    for kind, excerpt, box, line in _text_elements(page, fitz):
        yield kind, excerpt, box, "", line
    for info in page.get_image_info():
        excerpt = f"{info['width']} x {info['height']} px"
        x0, y0, x1, y1 = info["bbox"]
        yield "image", excerpt, (x0, y0, x1, y1), "", None
    for path, shown in _paths(page, fitz):
        x0, y0, x1, y1 = shown
        excerpt = (
            f"{(x1 - x0) * _MM_PER_PT:.0f} x {(y1 - y0) * _MM_PER_PT:.0f} mm"
        )
        layer = path.get("layer") or ""
        yield "drawing", excerpt, (x0, y0, x1, y1), layer, None
    for annot in page.annots():
        content = annot.info.get("content", "")[:_EXCERPT]
        rect = annot.rect
        box = (rect.x0, rect.y0, rect.x1, rect.y1)
        yield "annotation", content, box, "", None


def _is_background(kind: str, box: _Box, sheet: _Box, slack: float) -> bool:
    """Whether a picture or fill covers the sheet on purpose."""
    return (
        kind in ("image", "drawing")
        and box[0] <= sheet[0] + slack
        and box[1] <= sheet[1] + slack
        and box[2] >= sheet[2] - slack
        and box[3] >= sheet[3] - slack
    )


def _worst(sides: dict[str, float], slack: float) -> tuple[str, float] | None:
    """Return the side crossed the furthest, when beyond the tolerance."""
    edge = max(sides, key=sides.__getitem__)
    return (edge, sides[edge]) if sides[edge] > slack else None


def _past_bleed(
    box: _Box, sheet: _Box, reach: float, slack: float
) -> tuple[str, float] | None:
    """Return the worst crossing of page art past its declared reach."""
    return _worst(
        {
            "left": sheet[0] - reach - box[0],
            "top": sheet[1] - reach - box[1],
            "right": box[2] - sheet[2] - reach,
            "bottom": box[3] - sheet[3] - reach,
        },
        slack,
    )


def _grown(content: _Box, sheet: _Box, by: float) -> _Box:
    """Return ``content`` grown ``by`` on every side, within the sheet."""
    return (
        max(sheet[0], content[0] - by),
        max(sheet[1], content[1] - by),
        min(sheet[2], content[2] + by),
        min(sheet[3], content[3] + by),
    )


def _excess(
    box: _Box, sheet: _Box, content: _Box, slack: float
) -> tuple[str, float] | None:
    """Return ``(edge, points)`` for the worst crossing of ``box``."""
    off_sheet = _worst(
        {
            "left": sheet[0] - box[0],
            "top": sheet[1] - box[1],
            "right": box[2] - sheet[2],
            "bottom": box[3] - sheet[3],
        },
        slack,
    )
    if off_sheet is not None:
        return off_sheet
    in_band = (
        box[2] <= content[0] + slack
        or box[0] >= content[2] - slack
        or box[3] <= content[1] + slack
        or box[1] >= content[3] - slack
    )
    if in_band:
        return None
    return _worst(
        {
            "left": content[0] - box[0],
            "top": content[1] - box[1],
            "right": box[2] - content[2],
            "bottom": box[3] - content[3],
        },
        slack,
    )


def _bleeds(kind: str, box: _Box, sheet: _Box, slack: float) -> bool:
    """Whether a picture or shape is set flush with an edge of the sheet."""
    return kind in ("image", "drawing") and any(
        abs(value - edge) <= slack
        for value, edge in zip(box, sheet, strict=True)
    )


def find_pdf_overflows(
    pdf_path: str | Path,
    *,
    margins_mm: tuple[float, float, float, float],
    two_sided: bool,
    bleed_pages: Collection[int] = (),
    decoration_bleed_mm: float | None = None,
    frame_reach_mm: float | None = None,
) -> list[Overflow]:
    """Return every element of ``pdf_path`` that crosses its area.

    Args:
        pdf_path: The printed document.
        margins_mm: ``(top, bottom, inner, outer)`` the layout declares.
        two_sided: Whether even pages mirror inner and outer.
        bleed_pages: 1-based pages the layout prints to the sheet edge (a
            cover); on those only leaving the sheet is an overflow.
        decoration_bleed_mm: How far past the sheet the layout declares its
            page art may reach. ``None`` when the layout declares none; the
            art is then held to the same area as everything else.
        frame_reach_mm: How far past the content area the layout declares the
            art around its content may reach, never leaving the sheet.
            ``None`` when the layout declares none.

    Returns:
        The overflows, in page order.

    Raises:
        FileNotFoundError: When the document is not on disk.
    """
    import pymupdf  # noqa: PLC0415

    path = Path(pdf_path)
    if not path.is_file():
        raise FileNotFoundError(f"no such PDF to check: {path}")
    top, bottom, inner, outer = (value / _MM_PER_PT for value in margins_mm)
    slack = _TOLERANCE_MM / _MM_PER_PT
    reach = (
        None
        if decoration_bleed_mm is None
        else decoration_bleed_mm / _MM_PER_PT
    )
    frame = None if frame_reach_mm is None else frame_reach_mm / _MM_PER_PT
    found: list[Overflow] = []
    with pymupdf.open(path) as document:
        for number, page in enumerate(document.pages(), start=1):
            width, height = page.rect.width, page.rect.height
            sheet = (0.0, 0.0, width, height)
            mirrored = two_sided and number % 2 == 0
            left, right = (outer, inner) if mirrored else (inner, outer)
            content = (left, top, width - right, height - bottom)
            if number in bleed_pages:
                content = sheet
            ink_of = _ink_reader(page, pymupdf)
            for kind, excerpt, box, layer, line in _elements(page, pymupdf):
                if _is_background(kind, box, sheet, slack):
                    continue
                if reach is not None and layer == DECORATION_LAYER:
                    worst = _past_bleed(box, sheet, reach, slack)
                else:
                    bled = _bleeds(kind, box, sheet, slack)
                    area = content
                    if frame is not None and layer == FRAME_LAYER:
                        area = _grown(content, sheet, frame)
                    if bled:
                        area = sheet
                    worst = _excess(box, sheet, area, slack)
                    if worst is not None and line is not None:
                        box = ink_of(line) or line.unread
                        worst = _excess(box, sheet, area, slack)
                if worst is None:
                    continue
                edge, points = worst
                found.append(
                    Overflow(number, kind, excerpt, edge, points * _MM_PER_PT)
                )
    return found


def require_pdf_fits(
    pdf_path: str | Path,
    *,
    margins_mm: tuple[float, float, float, float],
    two_sided: bool,
    bleed_pages: Collection[int] = (),
    decoration_bleed_mm: float | None = None,
    frame_reach_mm: float | None = None,
) -> None:
    """Raise when anything in ``pdf_path`` crosses its area.

    Raises:
        LayoutOverflowError: Naming page, element kind, text and overshoot.
    """
    overflows = find_pdf_overflows(
        pdf_path,
        margins_mm=margins_mm,
        two_sided=two_sided,
        bleed_pages=bleed_pages,
        decoration_bleed_mm=decoration_bleed_mm,
        frame_reach_mm=frame_reach_mm,
    )
    if overflows:
        raise LayoutOverflowError(str(pdf_path), overflows)
