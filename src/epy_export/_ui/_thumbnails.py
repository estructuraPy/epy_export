"""Miniature pages of an identity and of a page format, drawn with QPainter.

Two independent axes decide how a document looks, and each has its own
thumbnail. :func:`identity_thumbnail` is a miniature PAGE in one
identity: its palette, its heading treatment (colour, size, rule, case,
numbering), its decorations and frames, the families of its fonts and
the way its tables are ruled. :func:`format_thumbnail` is a miniature of
a page FORMAT, drawn in neutral greys so the composition reads alone:
columns, a magazine grid, comic panels, or the blocks of a letter, memo
or quotation.

Everything drawn is read from epy_docs through
``epy_export._core._styles._appearance``; there is no catalogue here.
Only the sizes of the strokes and of the sample type are chosen for
legibility: a thumbnail a hundred pixels wide cannot show nine-point
text, so the type is drawn larger than life (``TEXT_BOOST``) and the
body text as bars.

Qt loads here, so whatever imports this module must have called
:func:`epy_export.pin_system_icu` first.
"""

from __future__ import annotations

from collections.abc import Sequence
from functools import cache
from pathlib import Path

from PySide6.QtCore import QPointF, QRectF, QSize, Qt
from PySide6.QtGui import (
    QBrush,
    QColor,
    QFont,
    QFontDatabase,
    QPainter,
    QPen,
    QPixmap,
    QPolygonF,
)

from epy_export._core._styles import _appearance as _look
from epy_export._core._styles._appearance import (
    AppearanceError,
    CustomTile,
    FormatLook,
    FormBlock,
    IdentityLook,
    Shape,
)

__all__ = [
    "FORMAT_THUMBNAIL",
    "IDENTITY_THUMBNAIL",
    "custom_thumbnail",
    "draw_format",
    "draw_identity",
    "format_thumbnail",
    "identity_thumbnail",
]

IDENTITY_THUMBNAIL = QSize(136, 176)
FORMAT_THUMBNAIL = QSize(136, 176)

POINT_MM = 25.4 / 72
"""Millimetres in one typographic point."""
PAD = 2.0
"""Pixels between the page and the edge of the thumbnail."""
TEXT_BOOST = 1.8
"""How much larger than life the sample type and the rules are drawn."""
SAMPLE = "Aa"
SAMPLE_UPPER = "AA"
SAMPLE_CODE = "x=1"
UNSPECIFIED_BAR_MM = 12.0
"""Width of the bar that stands for a decoration text with no width."""
LINE_FRACTION = 0.45
LARGE_LINE_FRACTION = 0.62
LOGO_ASPECT = 2.5
"""Width of a logo placeholder as a multiple of its height."""
LARGE_LINE_PT = 14.0
ITEM_ROWS = 4
ACCOUNT_ROWS = 2
SERIES_BARS = 6
CHART_MM = 22.0
PARAGRAPH_LINES = 4
MIN_PITCH = 2.6
MIN_BAR = 1.2
MIN_PEN = 0.6
CONTENTS_ROWS = 4
CHIP_DIVISOR = 9
CHROME_BAND = 0.12
CHROME_INSET = 0.1
CHROME_BAR = 0.5

# Neutral palette of the format thumbnails: the format is drawn without
# an identity so that composition, not colour, is what is compared.
PAGE = QColor(255, 255, 255)
PAGE_EDGE = QColor(160, 166, 174)
INK = QColor(70, 76, 84)
MUTED = QColor(176, 182, 190)
FAINT = QColor(222, 226, 231)
ACCENT = QColor(52, 96, 150)


def _qcolor(rgb: Sequence[int], alpha: int = 255) -> QColor:
    return QColor(int(rgb[0]), int(rgb[1]), int(rgb[2]), alpha)


@cache
def _family(path: Path) -> str:
    """Register a font file with Qt once and return its family name."""
    font_id = QFontDatabase.addApplicationFont(str(path))
    families = QFontDatabase.applicationFontFamilies(font_id)
    if font_id < 0 or not families:
        raise AppearanceError(f"Qt could not load the font file {path}")
    return families[0]


def _font(path: Path, pixel_size: float, *, bold: bool) -> QFont:
    font = QFont(_family(path))
    font.setPixelSize(max(1, round(pixel_size)))
    font.setBold(bold)
    return font


def _blank(size: QSize) -> QPixmap:
    pixmap = QPixmap(size)
    pixmap.fill(Qt.GlobalColor.transparent)
    return pixmap


def _painter(pixmap: QPixmap) -> QPainter:
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    painter.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    return painter


class _Sheet:
    """The page fitted into the thumbnail: millimetres to pixels."""

    def __init__(
        self,
        painter: QPainter,
        size: QSize,
        page_mm: tuple[float, float],
        margins_mm: tuple[float, float, float, float],
    ) -> None:
        self.painter = painter
        self.page_mm = page_mm
        self.scale = min(
            (size.width() - 2 * PAD) / page_mm[0],
            (size.height() - 2 * PAD) / page_mm[1],
        )
        self.left = (size.width() - page_mm[0] * self.scale) / 2
        self.top = (size.height() - page_mm[1] * self.scale) / 2
        self.margins = margins_mm

    def x(self, mm: float) -> float:
        return self.left + mm * self.scale

    def y(self, mm: float) -> float:
        return self.top + mm * self.scale

    def px(self, mm: float) -> float:
        return mm * self.scale

    def pen_px(self, points: float) -> float:
        return max(MIN_PEN, points * POINT_MM * self.scale * TEXT_BOOST)

    def rect(
        self, x_mm: float, y_mm: float, w_mm: float, h_mm: float
    ) -> QRectF:
        return QRectF(self.x(x_mm), self.y(y_mm), self.px(w_mm), self.px(h_mm))

    @property
    def text_left(self) -> float:
        return self.margins[2]

    @property
    def text_top(self) -> float:
        return self.margins[0]

    @property
    def text_width(self) -> float:
        return self.page_mm[0] - self.margins[2] - self.margins[3]

    @property
    def text_height(self) -> float:
        return self.page_mm[1] - self.margins[0] - self.margins[1]

    def page(self, fill: QColor) -> None:
        self.painter.setPen(QPen(PAGE_EDGE, 1.0))
        self.painter.setBrush(fill)
        self.painter.drawRect(self.rect(0.0, 0.0, *self.page_mm))

    def clip(self) -> None:
        self.painter.setClipRect(self.rect(0.0, 0.0, *self.page_mm))

    def bar(
        self,
        x_mm: float,
        y_mm: float,
        w_mm: float,
        h_px: float,
        color: QColor,
    ) -> None:
        self.painter.setPen(Qt.PenStyle.NoPen)
        self.painter.setBrush(color)
        self.painter.drawRoundedRect(
            QRectF(self.x(x_mm), self.y(y_mm), self.px(w_mm), h_px), 1.0, 1.0
        )

    def hline(
        self,
        x_mm: float,
        y_mm: float,
        w_mm: float,
        width_px: float,
        color: QColor,
    ) -> None:
        self.painter.setPen(QPen(color, width_px))
        self.painter.drawLine(
            QPointF(self.x(x_mm), self.y(y_mm)),
            QPointF(self.x(x_mm + w_mm), self.y(y_mm)),
        )

    def paragraph(
        self,
        x_mm: float,
        y_mm: float,
        w_mm: float,
        lines: int,
        pitch_px: float,
        color: QColor,
    ) -> float:
        """Draw ``lines`` bars, the last one short; return the next y in mm."""
        for index in range(lines):
            short = 0.55 if index == lines - 1 else 1.0
            self.bar(
                x_mm,
                y_mm + index * pitch_px / self.scale,
                w_mm * short,
                max(MIN_BAR, pitch_px * 0.42),
                color,
            )
        return y_mm + lines * pitch_px / self.scale


# --------------------------------------------------------------------------- #
# Identity
# --------------------------------------------------------------------------- #
def _draw_shape(sheet: _Sheet, shape: Shape) -> None:
    painter = sheet.painter
    pen = (
        QPen(_qcolor(shape.stroke), sheet.pen_px(shape.stroke_pt))
        if shape.stroke is not None
        else QPen(Qt.PenStyle.NoPen)
    )
    brush = (
        QBrush(_qcolor(shape.fill))
        if shape.fill is not None
        else QBrush(Qt.BrushStyle.NoBrush)
    )
    points = [QPointF(sheet.x(px), sheet.y(py)) for px, py in shape.points]
    painter.setPen(pen)
    painter.setBrush(brush)
    if shape.kind == "line":
        painter.drawPolyline(QPolygonF(points))
    elif shape.kind == "poly":
        painter.drawPolygon(QPolygonF(points))
    elif shape.kind == "circle":
        radius = sheet.px(shape.radius_mm)
        painter.drawEllipse(points[0], radius, radius)
    else:
        width = shape.width_mm or UNSPECIFIED_BAR_MM
        height = max(MIN_BAR, shape.size_pt * POINT_MM * sheet.scale * 0.6)
        painter.drawRoundedRect(
            QRectF(points[0].x(), points[0].y(), sheet.px(width), height),
            1.0,
            1.0,
        )


def _sample(
    sheet: _Sheet,
    look: IdentityLook,
    role: str,
    text: str,
    x_mm: float,
    y_mm: float,
    w_mm: float,
    size_pt: float,
    color: QColor,
    *,
    bold: bool,
    align: str,
) -> float:
    """Draw ``text`` in the identity's ``role`` font; return its height."""
    pixel = max(8.0, size_pt * POINT_MM * sheet.scale * TEXT_BOOST)
    font = _font(look.font_files[role], pixel, bold=bold)
    sheet.painter.setFont(font)
    sheet.painter.setPen(color)
    flag = {
        "left": Qt.AlignmentFlag.AlignLeft,
        "center": Qt.AlignmentFlag.AlignHCenter,
        "right": Qt.AlignmentFlag.AlignRight,
    }[align]
    height = pixel * 1.25
    sheet.painter.drawText(
        QRectF(sheet.x(x_mm), sheet.y(y_mm), sheet.px(w_mm), height),
        int(flag | Qt.AlignmentFlag.AlignVCenter),
        text,
    )
    return height


def _heading(
    sheet: _Sheet, look: IdentityLook, level: int, y_mm: float
) -> float:
    """Draw heading ``level`` (0-based) with its rule; return the next y."""
    spec = look.headings[level]
    x, w = sheet.text_left, sheet.text_width
    color = _qcolor(spec.rgb)
    text = SAMPLE_UPPER if spec.upper else SAMPLE
    pen = sheet.pen_px(spec.rule_pt)
    gap = 0.8
    if spec.rule == "above":
        sheet.hline(x, y_mm, w, pen, _qcolor(spec.rule_rgb))
        y_mm += gap + pen / sheet.scale
    if level == 0 and look.numbering:
        sheet.bar(x, y_mm + 1.2, 3.0, 2.2, _qcolor(look.number_rgb))
        text_x, text_w = x + 4.2, w - 4.2
    else:
        text_x, text_w = x, w
    height = _sample(
        sheet,
        look,
        "heading",
        text,
        text_x,
        y_mm,
        text_w,
        spec.size_pt,
        color,
        bold=spec.bold,
        align=spec.align,
    )
    y_mm += height / sheet.scale
    if spec.rule in ("below", "double_below"):
        sheet.hline(x, y_mm, w, pen, _qcolor(spec.rule_rgb))
        y_mm += gap
    if spec.rule == "double_below":
        sheet.hline(x, y_mm, w, max(MIN_PEN, pen / 3), _qcolor(spec.rule_rgb))
        y_mm += gap
    return y_mm + gap


def _table(sheet: _Sheet, look: IdentityLook, y_mm: float) -> float:
    """Draw a three-row table in the identity's rules; return the next y."""
    spec = look.table
    x, w = sheet.text_left, sheet.text_width
    row = 3.4
    outer = sheet.pen_px(spec.rule_outer_pt)
    inner = sheet.pen_px(spec.rule_inner_pt)
    head = sheet.pen_px(spec.rule_head_pt)
    rule = _qcolor(spec.rule_rgb)
    if spec.head_style == "fill":
        sheet.painter.setPen(Qt.PenStyle.NoPen)
        sheet.painter.setBrush(_qcolor(spec.head_fill))
        sheet.painter.drawRect(sheet.rect(x, y_mm, w, row))
    if spec.stripe:
        sheet.painter.setPen(Qt.PenStyle.NoPen)
        sheet.painter.setBrush(_qcolor(spec.stripe_fill))
        sheet.painter.drawRect(sheet.rect(x, y_mm + 2 * row, w, row))
    head_ink = _qcolor(
        spec.head_ink if spec.head_style == "fill" else look.ink_rgb
    )
    for index in range(3):
        top = y_mm + index * row
        ink = head_ink if index == 0 else _qcolor(look.ink_rgb, 150)
        for cell in range(3):
            sheet.bar(x + 1.2 + cell * w / 3, top + 1.1, w / 3 - 4.0, 1.6, ink)
    sheet.hline(x, y_mm, w, max(outer, MIN_PEN), rule)
    sheet.hline(x, y_mm + row, w, max(head, MIN_PEN), rule)
    if spec.rules in ("horizontal", "grid"):
        sheet.hline(x, y_mm + 2 * row, w, max(inner, MIN_PEN), rule)
    sheet.hline(x, y_mm + 3 * row, w, max(outer, MIN_PEN), rule)
    if spec.rules == "grid":
        sheet.painter.setPen(QPen(rule, max(inner, MIN_PEN)))
        for cell in range(4):
            cx = sheet.x(x + cell * w / 3)
            sheet.painter.drawLine(
                QPointF(cx, sheet.y(y_mm)),
                QPointF(cx, sheet.y(y_mm + 3 * row)),
            )
    return y_mm + 3 * row + 2.4


def _code(sheet: _Sheet, look: IdentityLook, y_mm: float) -> float:
    x, w = sheet.text_left, sheet.text_width
    sheet.painter.setPen(Qt.PenStyle.NoPen)
    sheet.painter.setBrush(_qcolor(look.code_rgb))
    sheet.painter.drawRect(sheet.rect(x, y_mm, w, 6.0))
    _sample(
        sheet,
        look,
        "code",
        SAMPLE_CODE,
        x + 1.5,
        y_mm + 0.4,
        w - 3.0,
        look.body_pt,
        _qcolor(look.ink_rgb),
        bold=False,
        align="left",
    )
    return y_mm + 8.0


def _chart(sheet: _Sheet, look: IdentityLook, y_mm: float) -> float:
    """Draw a small bar chart in the identity's series colours."""
    x, w = sheet.text_left, sheet.text_width
    count = len(look.series[:SERIES_BARS])
    step = w / count
    sheet.painter.setPen(Qt.PenStyle.NoPen)
    for index, rgb in enumerate(look.series[:SERIES_BARS]):
        height = CHART_MM * (0.45 + 0.55 * ((index * 5) % count + 1) / count)
        sheet.painter.setBrush(_qcolor(rgb))
        sheet.painter.drawRect(
            sheet.rect(
                x + index * step + 1.0,
                y_mm + CHART_MM - height,
                step - 2.0,
                height,
            )
        )
    sheet.hline(x, y_mm + CHART_MM, w, 1.0, _qcolor(look.ink_rgb))
    sheet.bar(
        x, y_mm + CHART_MM + 1.6, w * 0.5, MIN_BAR, _qcolor(look.ink_rgb, 110)
    )
    return y_mm + CHART_MM + 5.0


def draw_identity(look: IdentityLook, size: QSize) -> QPixmap:
    """Draw a miniature page of ``look`` into a pixmap of ``size``."""
    pixmap = _blank(size)
    painter = _painter(pixmap)
    try:
        sheet = _Sheet(painter, size, look.page_mm, look.margins_mm)
        sheet.page(_qcolor(look.page_rgb))
        sheet.clip()
        rule = _qcolor(look.rule_rgb)
        if look.header_rule_pt > 0:
            sheet.hline(
                sheet.text_left,
                sheet.text_top - look.header_sep_mm / 2,
                sheet.text_width,
                sheet.pen_px(look.header_rule_pt),
                rule,
            )
        if look.footer_rule_pt > 0:
            sheet.hline(
                sheet.text_left,
                look.page_mm[1] - look.margins_mm[1] + look.footer_sep_mm / 2,
                sheet.text_width,
                sheet.pen_px(look.footer_rule_pt),
                rule,
            )
        for shape in look.shapes:
            _draw_shape(sheet, shape)
        pitch = max(MIN_PITCH, look.body_pt * 1.3 * POINT_MM * sheet.scale)
        ink = _qcolor(look.ink_rgb, 150)
        y = _heading(sheet, look, 0, sheet.text_top)
        y = sheet.paragraph(
            sheet.text_left, y, sheet.text_width, PARAGRAPH_LINES, pitch, ink
        )
        y = _heading(sheet, look, 1, y + 1.0)
        y = sheet.paragraph(
            sheet.text_left, y, sheet.text_width, 3, pitch, ink
        )
        y = _table(sheet, look, y + 1.5)
        y = _code(sheet, look, y)
        y = _chart(sheet, look, y + 1.0)
        bottom = sheet.text_top + sheet.text_height
        lines = max(0, int((bottom - y) * sheet.scale / pitch))
        sheet.paragraph(
            sheet.text_left, y, sheet.text_width, lines, pitch, ink
        )
    finally:
        painter.end()
    return pixmap


def identity_thumbnail(
    identity: str, size: QSize = IDENTITY_THUMBNAIL
) -> QPixmap:
    """Return a miniature page in the identity ``identity``.

    Raises:
        AppearanceError: If epy_docs does not publish the identity.
        IdentityUnavailableError: If a font the identity needs is missing.
    """
    return draw_identity(_look.identity_look(identity), size)


def _chrome_page(tile: CustomTile, size: QSize) -> QPixmap:
    """Draw the miniature of a palette that carries no identity."""
    primary, accent, surface = (QColor(c) for c in tile.chips)
    pixmap = _blank(size)
    painter = _painter(pixmap)
    try:
        painter.fillRect(QRectF(0, 0, size.width(), size.height()), surface)
        band = size.height() * CHROME_BAND
        painter.fillRect(QRectF(0, 0, size.width(), band), primary)
        painter.fillRect(
            QRectF(
                size.width() * CHROME_INSET,
                band * 2,
                size.width() * CHROME_BAR,
                band,
            ),
            accent,
        )
        painter.setPen(QPen(PAGE_EDGE, 1.0))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRect(QRectF(0, 0, size.width() - 1, size.height() - 1))
    finally:
        painter.end()
    return pixmap


def custom_thumbnail(
    tile: CustomTile, size: QSize = IDENTITY_THUMBNAIL
) -> QPixmap:
    """Return the miniature of a custom theme: its identity and its chips.

    Raises:
        AppearanceError: If epy_docs does not publish the carried identity.
    """
    pixmap = (
        _chrome_page(tile, size)
        if not tile.identity_id
        else identity_thumbnail(tile.identity_id, size)
    )
    painter = _painter(pixmap)
    try:
        edge = max(4, size.width() // CHIP_DIVISOR)
        gap = max(1, edge // 4)
        for index, colour in enumerate(tile.chips):
            painter.setPen(QPen(PAGE_EDGE, 1.0))
            painter.setBrush(QColor(colour))
            painter.drawRect(
                QRectF(
                    gap + index * (edge + gap),
                    size.height() - edge - gap,
                    edge,
                    edge,
                )
            )
    finally:
        painter.end()
    return pixmap


# --------------------------------------------------------------------------- #
# Page format
# --------------------------------------------------------------------------- #
def _folio(sheet: _Sheet, look: FormatLook) -> None:
    if look.art:
        return
    sheet.bar(
        sheet.page_mm[0] / 2 - 4.0,
        sheet.page_mm[1] - sheet.margins[1] / 2,
        8.0,
        MIN_BAR,
        MUTED,
    )


def _draw_margins(sheet: _Sheet) -> None:
    sheet.painter.setPen(QPen(FAINT, 1.0, Qt.PenStyle.DotLine))
    sheet.painter.setBrush(Qt.BrushStyle.NoBrush)
    sheet.painter.drawRect(
        sheet.rect(
            sheet.text_left,
            sheet.text_top,
            sheet.text_width,
            sheet.text_height,
        )
    )


def _title_block(sheet: _Sheet, y: float) -> float:
    """A paper opens with a title block that spans the columns."""
    sheet.bar(sheet.text_left, y, sheet.text_width * 0.8, 3.2, ACCENT)
    sheet.bar(sheet.text_left, y + 5.0, sheet.text_width * 0.5, 2.0, MUTED)
    return y + 10.0


def _contents(sheet: _Sheet, y: float) -> float:
    """A format with a table of contents shows its entries and page bars."""
    for index in range(CONTENTS_ROWS):
        width = sheet.text_width * (0.55 - 0.08 * (index % 2))
        sheet.bar(sheet.text_left, y, width, 1.6, MUTED)
        sheet.bar(sheet.text_left + sheet.text_width - 4.0, y, 4.0, 1.6, MUTED)
        y += 3.4
    return y + 2.0


def _spine(sheet: _Sheet) -> None:
    """A two-sided format is bound along its inner edge."""
    sheet.painter.setPen(QPen(INK, 2.0))
    sheet.painter.drawLine(
        QPointF(sheet.x(0.0), sheet.y(0.0)),
        QPointF(sheet.x(0.0), sheet.y(sheet.page_mm[1])),
    )


def _columns_body(sheet: _Sheet, look: FormatLook) -> None:
    pitch = MIN_PITCH + 0.4
    y = sheet.text_top
    if look.cover_variant == "title_block":
        y = _title_block(sheet, y)
    else:
        sheet.bar(sheet.text_left, y, sheet.text_width * 0.6, 3.2, ACCENT)
        y += 4.5
    if look.contents:
        y = _contents(sheet, y)
    if look.two_sided:
        _spine(sheet)
    top = y
    for left, width in look.columns[0]:
        y = sheet.paragraph(
            sheet.text_left + left, top, width, 5, pitch, MUTED
        )
        sheet.painter.setPen(QPen(PAGE_EDGE, 1.0))
        sheet.painter.setBrush(FAINT)
        sheet.painter.drawRect(
            sheet.rect(sheet.text_left + left, y + 1.0, width, 22.0)
        )
        bottom = sheet.text_top + sheet.text_height
        lines = max(0, int((bottom - y - 25.0) * sheet.scale / pitch))
        y = sheet.paragraph(
            sheet.text_left + left, y + 25.0, width, lines, pitch, MUTED
        )
    sheet.hline(
        sheet.text_left,
        sheet.page_mm[1] - sheet.margins[1] + 4.0,
        sheet.text_width,
        1.0,
        MUTED,
    )


def _flow_body(sheet: _Sheet, look: FormatLook) -> None:
    pitch = MIN_PITCH + 0.4
    band = look.opening_mm
    if not look.art:
        sheet.painter.setPen(Qt.PenStyle.NoPen)
        sheet.painter.setBrush(INK)
        sheet.painter.drawRect(sheet.rect(0.0, 0.0, sheet.page_mm[0], band))
        sheet.bar(
            sheet.text_left, band * 0.45, sheet.text_width * 0.7, 4.0, PAGE
        )
        sheet.bar(
            sheet.text_left,
            band * 0.45 + 7.0,
            sheet.text_width * 0.45,
            2.0,
            MUTED,
        )
    free = sheet.page_mm[1] - sheet.margins[1] - band - 6.0
    spans = len(look.columns)
    section_h = (free - (spans - 1) * 14.0) / spans
    y = band + 6.0
    for index, columns in enumerate(look.columns):
        rule = look.column_rule_pt[index]
        lines = max(1, int(section_h * sheet.scale / pitch))
        for left, width in columns:
            sheet.paragraph(
                sheet.text_left + left, y, width, lines, pitch, MUTED
            )
        for (left, width), (nxt, _w) in zip(
            columns, columns[1:], strict=False
        ):
            gap_mid = sheet.text_left + (left + width + nxt) / 2
            sheet.painter.setPen(QPen(PAGE_EDGE, max(MIN_PEN, rule * 2)))
            sheet.painter.drawLine(
                QPointF(sheet.x(gap_mid), sheet.y(y)),
                QPointF(sheet.x(gap_mid), sheet.y(y + section_h)),
            )
        if look.side_caption and index == 0:
            left, width = columns[-1]
            sheet.painter.setPen(QPen(ACCENT, 1.0))
            sheet.painter.setBrush(FAINT)
            sheet.painter.drawRect(
                sheet.rect(sheet.text_left + left, y + 2.0, width, 14.0)
            )
        y += section_h
        if index < spans - 1:
            sheet.hline(
                sheet.text_left, y + 3.0, sheet.text_width, 3.0, ACCENT
            )
            sheet.bar(
                sheet.text_left + 8.0,
                y + 6.0,
                sheet.text_width * 0.6,
                2.0,
                INK,
            )
            y += 14.0


def _panels_body(sheet: _Sheet, look: FormatLook) -> None:
    rows = look.panel_rows
    row_h = (sheet.text_height - (rows - 1) * look.row_gap_mm) / rows
    border = sheet.pen_px(look.border_pt) * 0.7
    for index, panel in enumerate(look.panels):
        top = sheet.text_top + panel.row * (row_h + look.row_gap_mm)
        left = sheet.text_left + panel.x_mm
        points = [
            QPointF(
                sheet.x(left + ox * panel.width_mm), sheet.y(top + oy * row_h)
            )
            for ox, oy in panel.outline
        ]
        shadow = sheet.px(look.shadow_mm)
        sheet.painter.setPen(Qt.PenStyle.NoPen)
        sheet.painter.setBrush(MUTED)
        sheet.painter.drawPolygon(
            QPolygonF(
                [QPointF(p.x() + shadow, p.y() + shadow) for p in points]
            )
        )
        sheet.painter.setPen(QPen(INK, border))
        sheet.painter.setBrush(PAGE)
        sheet.painter.drawPolygon(QPolygonF(points))
        sheet.bar(left + 2.0, top + 2.0, panel.width_mm * 0.45, 2.2, ACCENT)
        if index % 2 == 0:
            sheet.painter.setPen(QPen(INK, 1.0))
            sheet.painter.setBrush(PAGE)
            sheet.painter.drawEllipse(
                sheet.rect(
                    left + panel.width_mm * 0.35,
                    top + row_h * 0.45,
                    panel.width_mm * 0.5,
                    row_h * 0.38,
                )
            )


def _form_height(block: FormBlock, parskip_mm: float) -> float:
    size = block.size_pt * POINT_MM
    heights = {
        "line": size * 1.25 + parskip_mm,
        "rule": block.pt * POINT_MM,
        "text": size * 1.25 + parskip_mm,
        "fields": block.rows * (size * 1.9 + parskip_mm),
        "items": (1 + ITEM_ROWS) * size * 1.9,
        "accounts": size * 1.25 + parskip_mm + (1 + ACCOUNT_ROWS) * size * 1.9,
        "totals": block.rows * (size * 1.6 + parskip_mm),
        "signature": block.height_mm,
        "logo": block.height_mm,
        "body": 0.0,
    }
    if block.kind not in heights:
        raise AppearanceError(
            f"form block kind {block.kind!r} is not drawable"
        )
    return block.space_before_mm + heights[block.kind] + block.space_after_mm


def _form_table(
    sheet: _Sheet, block: FormBlock, y: float, rows: int, bar_px: float
) -> None:
    """Draw a table of ``rows`` rows under a filled head, a bar per column."""
    x, w = sheet.text_left, sheet.text_width
    pitch = block.size_pt * POINT_MM * 1.9
    sheet.painter.setPen(Qt.PenStyle.NoPen)
    sheet.painter.setBrush(ACCENT)
    sheet.painter.drawRect(sheet.rect(x, y, w, pitch))
    pad = block.pad_pt * POINT_MM
    for row in range(rows):
        top = y + (row + 1) * pitch
        left = 0.0
        for fraction in block.fractions:
            sheet.bar(
                x + left * w + pad,
                top + 0.6,
                w * fraction - 2.0 * pad,
                bar_px,
                MUTED,
            )
            left += fraction
        sheet.hline(x, top + pitch, w, 1.0, FAINT)


def _form_block(
    sheet: _Sheet,
    block: FormBlock,
    y: float,
    body_mm: float,
    parskip_mm: float,
) -> None:
    """Draw one form block; ``_form_height`` has refused any unknown kind."""
    x, w = sheet.text_left, sheet.text_width
    y += block.space_before_mm
    size = block.size_pt * POINT_MM
    bar_px = max(MIN_BAR, sheet.px(size) * 0.7 * TEXT_BOOST)
    if block.kind in ("line", "text"):
        large = block.size_pt >= LARGE_LINE_PT
        width = w * (LARGE_LINE_FRACTION if large else LINE_FRACTION)
        left = x + (w - width if block.align == "right" else 0.0)
        sheet.bar(left, y, width, bar_px, ACCENT if large else INK)
    elif block.kind == "logo":
        width = block.height_mm * LOGO_ASPECT
        left = x + (w - width if block.align == "right" else 0.0)
        sheet.bar(left, y, width, sheet.px(block.height_mm), ACCENT)
    elif block.kind == "rule":
        sheet.hline(x, y, w, sheet.pen_px(block.pt), INK)
    elif block.kind == "fields":
        span = w / block.columns
        for row in range(block.rows):
            top = y + row * (size * 1.9 + parskip_mm)
            for column in range(block.columns):
                left = x + column * span
                sheet.bar(left, top, block.label_width_mm, bar_px, ACCENT)
                sheet.bar(
                    left + block.label_width_mm + 2.0,
                    top,
                    span * 0.4,
                    bar_px,
                    MUTED,
                )
            sheet.hline(x, top + size * 1.7, w, 1.0, FAINT)
    elif block.kind == "items":
        _form_table(sheet, block, y, ITEM_ROWS, bar_px)
    elif block.kind == "accounts":
        sheet.bar(x, y, w * LINE_FRACTION, bar_px, ACCENT)
        _form_table(
            sheet, block, y + size * 1.25 + parskip_mm, ACCOUNT_ROWS, bar_px
        )
    elif block.kind == "totals":
        for row in range(block.rows):
            top = y + row * (size * 1.6 + parskip_mm)
            last = row == block.rows - 1
            sheet.bar(
                x + w * 0.62, top, w * 0.38, bar_px, ACCENT if last else MUTED
            )
    elif block.kind == "signature":
        for line in range(block.rows):
            left = x + line * (block.width_mm + 6.0)
            sheet.hline(
                left, y + block.height_mm * 0.6, block.width_mm * 0.8, 1.0, INK
            )
            sheet.bar(
                left,
                y + block.height_mm * 0.75,
                block.width_mm * 0.55,
                bar_px,
                MUTED,
            )
    else:
        sheet.paragraph(
            x,
            y,
            w,
            max(1, int(sheet.px(body_mm) / MIN_PITCH)),
            MIN_PITCH,
            MUTED,
        )


def _form_body(sheet: _Sheet, look: FormatLook) -> None:
    parskip = look.block_parskip_pt * POINT_MM
    used = sum(_form_height(b, parskip) for b in look.blocks)
    body_mm = max(8.0, sheet.text_height - used)
    y = sheet.text_top
    for block in look.blocks:
        _form_block(sheet, block, y, body_mm, parskip)
        y += _form_height(block, parskip)
        y += body_mm if block.kind == "body" else 0.0


_BODIES = {
    "columns": _columns_body,
    "flow": _flow_body,
    "panels": _panels_body,
    "form": _form_body,
}


def draw_format(look: FormatLook, size: QSize) -> QPixmap:
    """Draw a miniature page of the format ``look`` into a pixmap."""
    pixmap = _blank(size)
    painter = _painter(pixmap)
    try:
        sheet = _Sheet(painter, size, look.page_mm, look.margins_mm)
        sheet.page(PAGE if look.page_rgb is None else _qcolor(look.page_rgb))
        sheet.clip()
        for shape in look.art:
            _draw_shape(sheet, shape)
        _draw_margins(sheet)
        _BODIES[look.mode](sheet, look)
        _folio(sheet, look)
    finally:
        painter.end()
    return pixmap


def format_thumbnail(
    format_id: str,
    size: QSize = FORMAT_THUMBNAIL,
    identity_id: str | None = None,
) -> QPixmap:
    """Return a miniature of the page format ``format_id``.

    With ``identity_id`` a flow format shows that identity's opening and
    per-page art on its paper.

    Raises:
        AppearanceError: If epy_docs does not publish the format or the
            identity.
    """
    return draw_format(_look.format_look(format_id, identity_id), size)
