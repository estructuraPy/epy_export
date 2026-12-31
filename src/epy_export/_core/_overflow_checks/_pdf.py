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

from collections.abc import Collection, Iterator
from pathlib import Path
from typing import Any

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
"""Vertical extent of a text line as fractions of its size, from the
baseline. The font's declared ascender box is taller than its ink and
would report every first line of a page."""
_EXCERPT = 60
_WHITE = 0.999

_Box = tuple[float, float, float, float]


def _text_elements(page: Any, fitz: Any) -> Iterator[tuple[str, str, _Box]]:
    """Yield every visible text span, including what lies off the sheet."""
    flags = fitz.TEXT_PRESERVE_WHITESPACE | fitz.TEXT_PRESERVE_LIGATURES
    for block in page.get_text("dict", flags=flags)["blocks"]:
        for line in block.get("lines", ()):
            upright = abs(line["dir"][1]) < 1e-3 and line["dir"][0] > 0
            for span in line["spans"]:
                text = span["text"].strip()
                if not text:
                    continue
                x0, y0, x1, y1 = span["bbox"]
                if upright:
                    baseline = span["origin"][1]
                    y0 = baseline - _CAP_HEIGHT * span["size"]
                    y1 = baseline + _DESCENT * span["size"]
                yield "text", text[:_EXCERPT], (x0, y0, x1, y1)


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
) -> Iterator[tuple[str, str, _Box, str]]:
    """Yield ``(kind, excerpt, box, layer)`` of everything on ``page``."""
    for kind, excerpt, box in _text_elements(page, fitz):
        yield kind, excerpt, box, ""
    for info in page.get_image_info():
        excerpt = f"{info['width']} x {info['height']} px"
        x0, y0, x1, y1 = info["bbox"]
        yield "image", excerpt, (x0, y0, x1, y1), ""
    for path, shown in _paths(page, fitz):
        x0, y0, x1, y1 = shown
        excerpt = (
            f"{(x1 - x0) * _MM_PER_PT:.0f} x {(y1 - y0) * _MM_PER_PT:.0f} mm"
        )
        yield "drawing", excerpt, (x0, y0, x1, y1), path.get("layer") or ""
    for annot in page.annots():
        content = annot.info.get("content", "")[:_EXCERPT]
        rect = annot.rect
        box = (rect.x0, rect.y0, rect.x1, rect.y1)
        yield "annotation", content, box, ""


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
            for kind, excerpt, box, layer in _elements(page, pymupdf):
                if _is_background(kind, box, sheet, slack):
                    continue
                if reach is not None and layer == DECORATION_LAYER:
                    worst = _past_bleed(box, sheet, reach, slack)
                elif frame is not None and layer == FRAME_LAYER:
                    grown = _grown(content, sheet, frame)
                    worst = _excess(box, sheet, grown, slack)
                else:
                    bled = _bleeds(kind, box, sheet, slack)
                    area = sheet if bled else content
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
