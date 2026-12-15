"""A neutral schematic thumbnail of a block layout, drawn from its regions.

The design-block pickers of the document apps show the TYPE of a layout at
a glance: a white card whose regions are drawn as headings, text bars,
image panels, code panels and framed panels. The look of an identity or a
page format is not drawn here (that is :mod:`epy_export._ui._thumbnails`);
this is a cheap QPainter draw that needs only a running ``QApplication``.

The geometry is data, never branches on a layout id: the app (or the
document assets it reads) declares each layout as :class:`SchematicRegion`
rows and this module is the single place that paints them.

Qt loads here, so whatever imports this module must have called
:func:`epy_export.pin_system_icu` first.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from PySide6.QtCore import QRectF, QSize, Qt
from PySide6.QtGui import QColor, QPainter, QPen, QPixmap

__all__ = [
    "SCHEMATIC_ROLES",
    "SCHEMATIC_THUMB",
    "SchematicError",
    "SchematicRegion",
    "schematic_preview",
]

SCHEMATIC_THUMB = QSize(104, 64)
SCHEMATIC_ROLES = ("heading", "text", "image", "code", "panel")

_MARGIN = 3.0
_RADIUS = 5.0
_INSET = (7.0, 6.0, -7.0, -6.0)

# Neutral palette, theme-agnostic on purpose: a layout picker chooses a
# type, not a style, so the schematic stays calm and legible in any theme.
CARD_BG = QColor("#ffffff")
CARD_BORDER = QColor("#c8ced6")
INK = QColor("#c2c8d0")
INK_STRONG = QColor("#9aa3ad")
ACCENT = QColor("#4c6ef5")
PANEL = QColor("#e4e8ee")
PANEL_DARK = QColor("#2b3138")
MUTED = QColor("#d7dce2")


class SchematicError(ValueError):
    """A region names a role the schematic cannot draw."""


@dataclass(frozen=True)
class SchematicRegion:
    """One region of a layout.

    Attributes:
        role: How it is drawn; one of :data:`SCHEMATIC_ROLES`.
        rect: ``(x, y, width, height)`` in percent of the layout area.
    """

    role: str
    rect: tuple[float, float, float, float]


def _rounded(
    painter: QPainter, rect: QRectF, color: QColor, radius: float
) -> None:
    painter.setPen(Qt.PenStyle.NoPen)
    painter.setBrush(color)
    painter.drawRoundedRect(rect, radius, radius)


def _bars(
    painter: QPainter,
    rect: QRectF,
    *,
    count: int,
    color: QColor,
    height: float,
    gap: float,
) -> None:
    """Draw ``count`` stacked text bars, the last one shorter."""
    for index in range(count):
        width = rect.width() * (0.6 if index == count - 1 else 1.0)
        top = rect.y() + index * (height + gap)
        _rounded(painter, QRectF(rect.x(), top, width, height), color, 1.5)


def _draw_region(
    painter: QPainter, area: QRectF, region: SchematicRegion
) -> None:
    if region.role not in SCHEMATIC_ROLES:
        raise SchematicError(
            f"unknown schematic role {region.role!r}; "
            f"roles are {list(SCHEMATIC_ROLES)}"
        )
    x, y, w, h = region.rect
    rect = QRectF(
        area.x() + area.width() * x / 100.0,
        area.y() + area.height() * y / 100.0,
        area.width() * w / 100.0,
        area.height() * h / 100.0,
    )
    if region.role == "heading":
        _rounded(
            painter,
            QRectF(rect.x(), rect.y(), rect.width() * 0.8, 4.0),
            ACCENT,
            2.0,
        )
    elif region.role == "image":
        _rounded(painter, rect, PANEL, 3.0)
    elif region.role == "code":
        _rounded(painter, rect, PANEL_DARK, 3.0)
    elif region.role == "panel":
        _rounded(painter, rect, MUTED, 3.0)
        inner = QRectF(
            rect.x() + 3, rect.y() + 3, rect.width() - 6, rect.height() - 6
        )
        _bars(painter, inner, count=2, color=INK_STRONG, height=2.5, gap=3.5)
    else:
        count = max(1, min(3, int(rect.height() // 6.5)))
        _bars(painter, rect, count=count, color=INK, height=2.5, gap=4.0)


def schematic_preview(
    regions: Sequence[SchematicRegion], size: QSize = SCHEMATIC_THUMB
) -> QPixmap:
    """Return a schematic thumbnail of a layout made of ``regions``.

    Args:
        regions: The layout's regions, painted in order.
        size: Pixmap size; :data:`SCHEMATIC_THUMB` when omitted.

    Returns:
        A transparent pixmap holding a white card with the regions on it.

    Raises:
        SchematicError: Naming a region role that cannot be drawn.
    """
    pixmap = QPixmap(size)
    pixmap.fill(Qt.GlobalColor.transparent)
    painter = QPainter(pixmap)
    try:
        painter.setRenderHint(QPainter.RenderHint.Antialiasing, True)
        card = QRectF(
            _MARGIN,
            _MARGIN,
            size.width() - 2 * _MARGIN,
            size.height() - 2 * _MARGIN,
        )
        _rounded(painter, card, CARD_BG, _RADIUS)
        area = card.adjusted(*_INSET)
        for region in regions:
            _draw_region(painter, area, region)
        pen = QPen(CARD_BORDER)
        pen.setWidthF(1.0)
        painter.setPen(pen)
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.drawRoundedRect(card, _RADIUS, _RADIUS)
    finally:
        painter.end()
    return pixmap
