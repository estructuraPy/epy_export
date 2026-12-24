"""Stamp backgrounds, watermarks, headers, footers and metadata on a PDF.

One owner for what every app in the ePy document family does to a
finished PDF. It lived twice -- ``epy_reports._core._pdf_footer`` and
``epy_slides._core._pdf_footer`` -- as 546 lines that differed in eight,
and all eight were comment text. A fix to one silently did not reach the
other, which is the whole reason this module exists here instead.

Named ``_pdf_stamps`` and not ``_pdf_footer``: it stamps five things and
the footer is one of them. The name was misleading in both copies.

The PDF is rewritten in place with PyMuPDF: every stamper draws straight
onto the pages of the opened document (under the page content for the
background, over it for everything else). Nothing is cloned or rebuilt,
so the document catalog -- the named destinations Chromium emits for
every anchored heading, figure and table, and the outline -- is never
touched, and the links that resolve through it keep working. A test
asserts the destinations and the outline survive each stamper.

**Order is not commutative and is the caller's to choose.**
:func:`add_page_background` draws UNDER the page; :func:`add_watermark`
draws over it. A watermark stamped before a background disappears
behind it, and the PDF still opens with the right page count. The two
apps genuinely differ here -- reports stamps background, watermark,
header, footer, metadata; slides stamps watermark and metadata only --
so this module does not impose an order. It only refuses to hide that
one exists.

PyMuPDF (and Pillow for the watermark) are imported lazily inside each
function, so this module imports cleanly without them; a named
:class:`RuntimeError` is raised only when a function that needs them is
actually called.
"""

from __future__ import annotations

import io
import os
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from epy_export._core._overflow_checks import LayoutOverflowError, Overflow

# Footer geometry / styling.
_MARGIN_MM = 15.0
_MM_TO_PT = 72.0 / 25.4
_FONT_NAME = "helv"  # PyMuPDF base-14 Helvetica
_FONT_SIZE = 8.0
_GRAY = 0.45  # muted gray (0 = black, 1 = white)

# Localized "Page X of Y" templates.
_PAGE_LABELS: dict[str, str] = {
    "en": "Page {current} of {total}",
    "es": "Pág. {current} de {total}",
}


def _pymupdf() -> Any:
    """Return the PyMuPDF module, or refuse naming what is missing."""
    try:
        import pymupdf  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover - env guard
        raise RuntimeError(
            "PDF stamping requires the 'PyMuPDF' package. "
            "Install it with: pip install PyMuPDF"
        ) from exc
    return pymupdf


def _save(document: Any, pdf_path: Path) -> None:
    """Write ``document`` over ``pdf_path`` and close it.

    The file is written beside the original and swapped in, so a failed
    write leaves the original intact.
    """
    scratch = pdf_path.with_name(pdf_path.name + ".stamp")
    try:
        document.save(str(scratch), deflate=True)
        document.close()
        os.replace(scratch, pdf_path)
    finally:
        scratch.unlink(missing_ok=True)


def _page_label(lang: str, current: int, total: int) -> str:
    """Return the localized page-number string for one page."""
    key = lang[:2].lower() if lang else "en"
    template = _PAGE_LABELS.get(key, _PAGE_LABELS["en"])
    return template.format(current=current, total=total)


_ROMAN_STEPS = [
    (1000, "m"), (900, "cm"), (500, "d"), (400, "cd"), (100, "c"),
    (90, "xc"), (50, "l"), (40, "xl"), (10, "x"), (9, "ix"),
    (5, "v"), (4, "iv"), (1, "i"),
]


def _roman(number: int) -> str:
    """Return ``number`` as a lowercase Roman numeral (front-matter style)."""
    if number <= 0:
        return str(number)
    out: list[str] = []
    for value, glyph in _ROMAN_STEPS:
        while number >= value:
            out.append(glyph)
            number -= value
    return "".join(out)


def extract_anchor_pages(pdf_path: Path) -> dict[str, int]:
    """Return ``anchor id → 1-based page`` from a Qt-generated PDF.

    Qt WebEngine records HTML element ids as PDF named destinations, so a
    first export pass yields the physical page of every anchored heading,
    figure, table and equation. The index blocks emit only links (no
    destinations), so every entry here points into the document body —
    ``min(result.values())`` is therefore the first content page.

    Returns an empty dict when the PDF has no named destinations (older
    Qt) or cannot be read, so the caller can skip the second pass
    gracefully.
    """
    pymupdf = _pymupdf()
    try:
        with pymupdf.open(str(pdf_path)) as document:
            names = document.resolve_names()
    except Exception:  # noqa: BLE001
        # PyMuPDF raises its own error classes for structurally corrupt or
        # truncated PDFs; a bad PDF must not crash the export.
        return {}
    # A destination the document cannot place (page -1) is unusable; the
    # caller's second pass is built to work from whatever survives here.
    return {
        name.lstrip("/"): int(dest["page"]) + 1
        for name, dest in names.items()
        if int(dest["page"]) >= 0
    }


def add_page_background(
    pdf_path: Path,
    color: str,
    *,
    start_page: int = 1,
) -> None:
    """Paint a solid full-sheet background behind every page, in place.

    Qt WebEngine lays out the body inside the printer margin, so the margin
    band of every page is left unpainted (white) even for colored themes —
    Chromium never paints the printer-margin area. This draws a ``color``
    rectangle covering the whole media box *below* the existing page
    content, so the theme background reaches the paper edges without
    touching the already-laid-out body, footnotes or overlays. The page
    keeps its links because the backdrop is drawn under it.

    Args:
        pdf_path: Path to an existing PDF; overwritten with the result.
        color: CSS hex color (``#RRGGBB``) of the theme page background.
            An empty or unparseable value leaves the PDF untouched.
        start_page: First 1-based page to paint (defaults to every page,
            cover and index pages included).

    Raises:
        RuntimeError: When PyMuPDF is not installed.
    """
    if not color:
        return
    pymupdf = _pymupdf()
    fill = _hex_rgb(color)
    if fill is None:
        return  # unparseable color → leave the PDF as-is
    document = pymupdf.open(str(pdf_path))
    for index, page in enumerate(document, start=1):
        if index >= start_page:
            page.draw_rect(
                page.mediabox, color=None, fill=fill, overlay=False
            )
    _save(document, pdf_path)


def _hex_rgb(color: str) -> tuple[float, float, float] | None:
    """Return ``#RRGGBB`` as unit-range RGB, or ``None`` when it is not one."""
    text = color.strip().lstrip("#")
    if len(text) != 6:
        return None
    try:
        return (
            int(text[0:2], 16) / 255.0,
            int(text[2:4], 16) / 255.0,
            int(text[4:6], 16) / 255.0,
        )
    except ValueError:
        return None


def add_watermark(
    pdf_path: Path,
    image_path: Path,
    *,
    opacity: float = 0.12,
    width_ratio: float = 0.7,
) -> None:
    """Stamp a faint grayscale watermark image onto every page, in place.

    The source image is desaturated to grayscale (so it never clashes with
    the document's colors) and drawn centered and translucent, washed out
    behind the text like a classic watermark. The original alpha channel is
    preserved and scaled by ``opacity`` so transparent logos stay clean.

    Args:
        pdf_path: Path to an existing PDF; overwritten with the result.
        image_path: Any raster/vector image readable by Pillow.
        opacity: Watermark strength in [0, 1] (default faint 0.12).
        width_ratio: Watermark width as a fraction of the page width.

    Raises:
        RuntimeError: When Pillow or PyMuPDF is not installed.
    """
    try:
        from PIL import Image  # noqa: PLC0415
    except ImportError as exc:  # pragma: no cover - env guard
        raise RuntimeError(
            "Watermarks require the 'Pillow' package. "
            "Install it with: pip install Pillow"
        ) from exc
    pymupdf = _pymupdf()

    if not Path(image_path).is_file():
        return  # nothing to stamp

    # Desaturate to grayscale, then rebuild as a translucent RGBA image so
    # only a faint gray ghost of the artwork remains.
    source = Image.open(str(image_path)).convert("RGBA")
    r, g, b, alpha = source.split()
    luminance = Image.merge("RGB", (r, g, b)).convert("L")
    faint = Image.merge("RGB", (luminance, luminance, luminance)).convert(
        "RGBA"
    )
    faint.putalpha(alpha.point(lambda v: int(v * opacity)))
    img_w, img_h = faint.size
    encoded = io.BytesIO()
    faint.save(encoded, format="PNG")
    png = encoded.getvalue()

    document = pymupdf.open(str(pdf_path))
    for page in document:
        box = page.mediabox
        draw_w = box.width * width_ratio
        draw_h = draw_w * img_h / img_w
        left = box.x0 + (box.width - draw_w) / 2.0
        top = box.y0 + (box.height - draw_h) / 2.0
        page.insert_image(
            pymupdf.Rect(left, top, left + draw_w, top + draw_h),
            stream=png,
            overlay=True,
        )
    _save(document, pdf_path)


def _page_stamp(
    index: int,
    start_page: int,
    content_total: int,
    lang: str,
    segments: list[tuple[int, str]] | None,
    page_numbers: bool,
) -> tuple[bool, str | None]:
    """Return ``(stamp, label)`` for one physical page.

    ``stamp`` is True when the page belongs to a numbered section (so the
    footer text is drawn); ``label`` is the page-number string, or None when
    numbering is off or the page is unnumbered front matter.

    With ``segments`` (sorted ``(start_page, style)`` boundaries), each
    section numbers from 1 in its own style (``roman`` or ``arabic``),
    restarting at every boundary; pages before the first boundary are
    unnumbered front matter. Without segments, the single-run
    behaviour applies: Arabic "Page X of Y" from ``start_page``.
    """
    if segments:
        current_segment: tuple[int, str] | None = None
        for seg_start, style in segments:
            if index >= seg_start:
                current_segment = (seg_start, style)
            else:
                break
        if current_segment is None:
            return (False, None)
        seg_start, style = current_segment
        if not page_numbers:
            return (True, None)
        number = index - seg_start + 1
        return (True, _roman(number) if style == "roman" else str(number))

    if index >= start_page:
        if not page_numbers:
            return (True, None)
        return (True, _page_label(lang, index - start_page + 1, content_total))
    return (False, None)


def _fitted_size(
    pymupdf: Any,
    text: str,
    available: float,
    page_number: int,
    min_font_pt: float,
) -> float:
    """Return the size at which ``text`` fits ``available`` points.

    Raises:
        LayoutOverflowError: When it would have to print below the smallest
            legible size: the text must be shortened.
    """
    width = pymupdf.get_text_length(
        text, fontname=_FONT_NAME, fontsize=_FONT_SIZE
    )
    if width <= available:
        return _FONT_SIZE
    size = _FONT_SIZE * available / width
    if size < min_font_pt:
        excess = (width * min_font_pt / _FONT_SIZE - available) / _MM_TO_PT
        raise LayoutOverflowError(
            "page stamp",
            [Overflow(page_number, "text", text[:60], "right", excess)],
        )
    return size


def add_footer(
    pdf_path: Path,
    footer_text: str,
    *,
    min_font_pt: float,
    page_numbers: bool,
    lang: str = "en",
    start_page: int = 1,
    segments: list[tuple[int, str]] | None = None,
) -> None:
    """Stamp pages of ``pdf_path`` with a footer, in place.

    Draws ``footer_text`` at the bottom-left and, when ``page_numbers`` is
    ``True``, a page-number string at the bottom-right.

    Args:
        min_font_pt: Smallest size the layout lets a long text shrink to.
        pdf_path: Path to an existing PDF; overwritten with the stamped
            version.
        footer_text: Static text drawn at the bottom-left.  May be empty.
        page_numbers: When ``True``, draw the page number at bottom-right.
        lang: Two-letter language tag selecting the page-number wording.
        start_page: First 1-based physical page to stamp.  Pages before
            this (cover and index pages — TOC / LOF / LOT / LOE) are
            passed through unchanged and carry no footer or page number.
            Page numbering restarts at 1 on ``start_page`` and the
            "of Y" total counts only the stamped (content) pages, so the
            front matter is effectively unnumbered.
        segments: Optional sorted list of ``(start_page, style)`` section
            boundaries (``style`` is ``"roman"`` or ``"arabic"``). When
            given, numbering restarts in each section's style — front matter
            in Roman, the body in Arabic, for example — and a bare numeral
            (``i``/``1``) is drawn instead of "Page X of Y".

    Raises:
        RuntimeError: When PyMuPDF is not installed.
    """
    pymupdf = _pymupdf()

    if not footer_text and not page_numbers:
        return  # nothing to stamp

    sorted_segments = sorted(segments) if segments else None

    document = pymupdf.open(str(pdf_path))
    total = len(document)
    # Page numbers restart at 1 on the first stamped (content) page and the
    # "of Y" total counts only those pages, so cover + index front matter
    # stays unnumbered instead of forcing the body to start at "Page N".
    content_total = max(total - start_page + 1, 0)
    margin = _MARGIN_MM * _MM_TO_PT
    gray = (_GRAY, _GRAY, _GRAY)

    for index, page in enumerate(document, start=1):
        stamp, label = _page_stamp(
            index, start_page, content_total, lang,
            sorted_segments, page_numbers,
        )
        if stamp and (footer_text or label):
            box = page.mediabox
            baseline = box.y1 - margin
            label_w = (
                pymupdf.get_text_length(
                    label, fontname=_FONT_NAME, fontsize=_FONT_SIZE
                )
                if label
                else 0.0
            )
            if footer_text:
                gap = _FONT_SIZE if label else 0.0
                available = box.width - 2 * margin - label_w - gap
                page.insert_text(
                    (box.x0 + margin, baseline),
                    footer_text,
                    fontname=_FONT_NAME,
                    fontsize=_fitted_size(
                        pymupdf, footer_text, available, index, min_font_pt
                    ),
                    color=gray,
                )
            if label:
                page.insert_text(
                    (box.x1 - margin - label_w, baseline),
                    label,
                    fontname=_FONT_NAME,
                    fontsize=_FONT_SIZE,
                    color=gray,
                )
    _save(document, pdf_path)


# Header geometry
_HEADER_ROW_H_PT = 12.0  # height of each row in points (~4.2 mm)
_HEADER_COLS = 3
_STROKE_GRAY = 0.70


def add_header(
    pdf_path: Path,
    cells: list[str],
    *,
    min_font_pt: float,
    lang: str = "en",  # noqa: ARG001 — reserved for future l10n
    start_page: int = 1,
) -> None:
    """Stamp a 2-row × 3-column grid header onto pages of ``pdf_path``.

    Up to 6 strings may be provided.  Cells are filled in row-major order::

        [cells[0]]  [cells[1]]  [cells[2]]   ← row 1
        [cells[3]]  [cells[4]]  [cells[5]]   ← row 2

    If only 3 values are given, a single-row header is drawn.  Columns are
    left-, center-, and right-aligned respectively.  The grid is placed in
    the top page margin (≈15 mm from the paper edge) so it never overlaps
    the document body.

    Args:
        min_font_pt: Smallest size the layout lets a long text shrink to.
        pdf_path: Path to an existing PDF; overwritten with the stamped
            version.
        cells: Up to 6 strings for the header grid.  Missing cells default to
            empty strings.
        lang: Two-letter language tag (reserved; not used currently).
        start_page: First 1-based page number to stamp.  Pages before this
            (e.g. a cover page) are passed through unchanged.

    Raises:
        RuntimeError: When PyMuPDF is not installed.
    """
    cells = list(cells or [])
    if not any(cells):
        return

    pymupdf = _pymupdf()

    # Pad / truncate to exactly 6 cells
    cells = (cells + [""] * 6)[:6]
    has_row2 = any(cells[3:])
    n_rows = 2 if has_row2 else 1

    document = pymupdf.open(str(pdf_path))
    margin = _MARGIN_MM * _MM_TO_PT
    row_h = _HEADER_ROW_H_PT
    stroke = (_STROKE_GRAY, _STROKE_GRAY, _STROKE_GRAY)
    ink = (_GRAY, _GRAY, _GRAY)
    pad = 3  # inner horizontal padding in points

    for page_index, page in enumerate(document, start=1):
        if page_index < start_page:
            continue
        box = page.mediabox
        grid_x = box.x0 + margin
        grid_w = box.width - 2 * margin
        col_w = grid_w / _HEADER_COLS
        grid_top = box.y0 + margin  # top edge of the grid (page y grows down)
        grid_h = n_rows * row_h
        grid_bot = grid_top + grid_h

        shape = page.new_shape()
        shape.draw_rect(
            pymupdf.Rect(grid_x, grid_top, grid_x + grid_w, grid_bot)
        )
        for col in range(1, _HEADER_COLS):
            x = grid_x + col * col_w
            shape.draw_line((x, grid_top), (x, grid_bot))
        if n_rows == 2:
            shape.draw_line(
                (grid_x, grid_top + row_h), (grid_x + grid_w, grid_top + row_h)
            )
        shape.finish(color=stroke, fill=None, width=0.5)
        shape.commit()

        for i, text in enumerate(cells[: n_rows * _HEADER_COLS]):
            if not text:
                continue
            row = i // _HEADER_COLS
            col = i % _HEADER_COLS
            y_base = grid_top + row * row_h + row_h / 2 + _FONT_SIZE / 4
            x_left = grid_x + col * col_w
            size = _fitted_size(
                pymupdf, text, col_w - 2 * pad, page_index, min_font_pt
            )
            text_w = pymupdf.get_text_length(
                text, fontname=_FONT_NAME, fontsize=size
            )
            if col == 0:
                x = x_left + pad
            elif col == 1:
                x = x_left + col_w / 2 - text_w / 2
            else:
                x = x_left + col_w - pad - text_w
            page.insert_text(
                (x, y_base),
                text,
                fontname=_FONT_NAME,
                fontsize=size,
                color=ink,
            )
    _save(document, pdf_path)


def add_metadata(
    pdf_path: Path,
    *,
    title: str = "",
    author: str = "",
    subject: str = "",
    keywords: str = "",
    rights: str = "",
    creator: str,
    producer: str,
) -> None:
    """Embed document metadata (including copyright) into a PDF, in place.

    Writes the standard PDF ``/Info`` entries — title, author, subject,
    keywords, creator, producer — plus a custom ``/Copyright`` key, so the
    exported file always carries authorship and rights information. This is
    both attribution and a lightweight ownership marker: the rights notice
    travels with the file. Empty values are skipped; ``creator`` and
    ``producer`` are always set.

    Only the metadata dictionary is updated (pages, links, named
    destinations and outline are untouched).

    Args:
        pdf_path: Path to an existing PDF; overwritten with the result.
        title: Document title.
        author: Document author.
        subject: Short description / subtitle.
        keywords: Comma-separated keywords.
        rights: Copyright / rights notice (e.g. ``"© 2026 ACME"``).
        creator: Authoring application name. Required, with no
            default: four applications share one frozen runtime, so
            a default here is a global that silently mislabels a PDF
            the day the wrong caller omits it. Omitting it now is a
            TypeError at test time instead.
        producer: Producing application and organisation. Required,
            for the same reason.

    Raises:
        RuntimeError: When PyMuPDF is not installed.
    """
    pymupdf = _pymupdf()

    given = {
        "title": title,
        "author": author,
        "subject": subject,
        "keywords": keywords,
        "creator": creator,
        "producer": producer,
    }
    document = pymupdf.open(str(pdf_path))
    info = {
        key: value
        for key, value in document.metadata.items()
        if key in given or key in ("creationDate", "modDate", "trapped")
    }
    info.update({key: value for key, value in given.items() if value})
    document.set_metadata(info)
    if rights:
        info_xref = int(document.xref_get_key(-1, "Info")[1].split()[0])
        document.xref_set_key(
            info_xref, "Copyright", pymupdf.get_pdf_str(rights)
        )
    _save(document, pdf_path)


def _scale_page(page: Any, factor: float) -> None:
    """Scale one page's drawing, its sheet and its links by ``factor``."""
    pymupdf = _pymupdf()
    document = page.parent
    links = page.get_links()
    page.clean_contents()
    xref = page.get_contents()[0]
    content = document.xref_stream(xref)
    wrapped = (
        f"q {factor:.6f} 0 0 {factor:.6f} 0 0 cm\n".encode("ascii")
        + content
        + b"\nQ"
    )
    document.update_stream(xref, wrapped)
    box = page.mediabox
    page.set_mediabox(
        pymupdf.Rect(
            box.x0 * factor, box.y0 * factor, box.x1 * factor, box.y1 * factor
        )
    )
    for link in links:
        link["from"] = pymupdf.Rect(link["from"]) * factor
        page.update_link(link)


def scale_pages_to_width(
    pdf_path: Path, target_width_in: float
) -> None:
    """Scale every page of ``pdf_path`` to ``target_width_in``, vector-safe.

    reveal sizes the print page to the 960 px deck, which Qt prints a touch
    under the 16:9 PowerPoint size; the exact printed width also drifts a few
    percent from the requested page layout. Scaling the finished *vector* PDF
    to the target width (computed per page from its real media box, so the
    drift is absorbed) keeps the text crisp and gives the deck the larger
    widescreen sheet. The aspect ratio is preserved (one uniform scale), and
    the links are scaled with the page.
    """
    pymupdf = _pymupdf()
    target_pt = target_width_in * 72.0
    document = pymupdf.open(str(pdf_path))
    for page in document:
        _scale_page(page, target_pt / float(page.mediabox.width))
    _save(document, pdf_path)


def _fit_to(
    source: Any, width_pt: float, height_pt: float
) -> Any:
    """Return ``source`` with the pages that do not match the sheet scaled.

    A cover drawn on A4 dropped into a Letter document is visibly the
    wrong size, and a reader who supplied a template did not ask for
    one page of their report to be a different shape from the rest.
    The scale is uniform, so nothing is stretched; a page already the
    right size is copied untouched rather than resampled.

    Args:
        source: The opened PDF whose pages are to be fitted.
        width_pt: The document's page width, in points.
        height_pt: The document's page height, in points.

    Returns:
        A new document with one page per page of ``source``.
    """
    pymupdf = _pymupdf()
    fitted = pymupdf.open()
    for number, page in enumerate(source):
        own_width = float(page.mediabox.width)
        own_height = float(page.mediabox.height)
        if (
            abs(own_width - width_pt) < 1.0
            and abs(own_height - height_pt) < 1.0
        ):
            fitted.insert_pdf(source, from_page=number, to_page=number)
            continue
        # The smaller of the two ratios: the page must FIT the sheet,
        # and scaling to the wider one would crop the other edge.
        factor = min(width_pt / own_width, height_pt / own_height)
        sheet = fitted.new_page(
            width=own_width * factor, height=own_height * factor
        )
        sheet.show_pdf_page(sheet.rect, source, number)
    return fitted


def _sheet(pdf_path: Path) -> tuple[float, float]:
    """Return the first page's size in points, as (width, height)."""
    pymupdf = _pymupdf()
    with pymupdf.open(str(pdf_path)) as document:
        first = document[0].mediabox
        return float(first.width), float(first.height)


def require_pdfs(items: Sequence[Path]) -> None:
    """Refuse unless every declared PDF is on disk, naming those that are not.

    A page a reader asked for and did not get is worse than an export
    that refuses: the refusal is read, the absence is discovered later
    by whoever received the document. The library raises on the FIRST
    file it cannot open, so a reader who mistyped two paths would fix
    one, run again and be told about the other -- which is why every
    missing name goes into one message.

    Callers that render before joining should call this up front, so a
    mistyped path costs a message instead of a full export.

    Args:
        items: The declared PDF paths, in the order given.

    Raises:
        FileNotFoundError: Naming every path that is not a file.
    """
    missing = [str(item) for item in items if not Path(item).is_file()]
    if missing:
        raise FileNotFoundError(
            "PDF pages to join were not found: " + ", ".join(missing)
        )


def _joined(pdf_path: Path, others: Sequence[Path], *, before: bool) -> None:
    """Merge ``others`` into ``pdf_path``, fitted to its sheet.

    Args:
        pdf_path: The document, rewritten in place.
        others: The PDFs to join, in the order given.
        before: Whether they go in front of the document.

    Raises:
        FileNotFoundError: Naming every file that is not there.
    """
    pymupdf = _pymupdf()
    require_pdfs(others)
    width_pt, height_pt = _sheet(pdf_path)
    # The document is opened and extended, never rebuilt: its catalog, and
    # with it the named destinations the index links to, stays as it is.
    document = pymupdf.open(str(pdf_path))
    at = 0
    for item in others:
        with pymupdf.open(str(item)) as joined:
            fitted = _fit_to(joined, width_pt, height_pt)
        position = at if before else len(document)
        document.insert_pdf(fitted, start_at=position)
        at += len(fitted)
        fitted.close()
    _save(document, pdf_path)


def prepend_pdf(pdf_path: Path, cover: Path | Sequence[Path]) -> None:
    """Put a reader's own pages in front of the document.

    Called AFTER the stamping, which is what keeps these pages out of
    the numbering: a cover template is front matter, and the body has
    already been renumbered from 1, so nothing the index says moves.

    Args:
        pdf_path: The finished document, rewritten in place.
        cover: The PDF, or PDFs, to put in front.

    Raises:
        FileNotFoundError: Naming what is not there.
    """
    items = [cover] if isinstance(cover, (str, Path)) else list(cover)
    _joined(pdf_path, [Path(item) for item in items], before=True)


def append_pdf(pdf_path: Path, annexes: Path | Sequence[Path]) -> None:
    """Put a reader's own pages after the document.

    Called BEFORE the stamping, which is what puts these pages INTO the
    numbering: they are part of the document, not front matter, and the
    footer that follows counts them with everything else.

    Args:
        pdf_path: The document so far, rewritten in place.
        annexes: The PDF, or PDFs, to append, in the order given.

    Raises:
        FileNotFoundError: Naming what is not there.
    """
    items = [annexes] if isinstance(annexes, (str, Path)) else list(annexes)
    _joined(pdf_path, [Path(item) for item in items], before=False)
