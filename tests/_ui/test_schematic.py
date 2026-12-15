"""The layout schematic: each role paints its colour, unknown roles refuse."""

from __future__ import annotations

import pytest

from epy_export._core._runtime import pin_system_icu

pin_system_icu()

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from epy_export._ui import schematic as sc  # noqa: E402

SIZE = QSize(208, 128)


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    return QApplication.instance() or QApplication([])


def _pixel(pixmap, x: int, y: int) -> str:
    return QColor(pixmap.toImage().pixel(x, y)).name()


def _centre(region: sc.SchematicRegion) -> tuple[int, int]:
    """The pixel at the middle of ``region`` on the default SIZE card."""
    left, top = 3.0 + 7.0, 3.0 + 6.0
    width, height = 208 - 6.0 - 14.0, 128 - 6.0 - 12.0
    x, y, w, h = region.rect
    return (
        int(left + width * (x + w / 2) / 100.0),
        int(top + height * (y + h / 2) / 100.0),
    )


def test_the_default_size_and_the_roles_are_published() -> None:
    assert QSize(104, 64) == sc.SCHEMATIC_THUMB
    assert sc.schematic_preview([]).size() == sc.SCHEMATIC_THUMB
    assert sc.SCHEMATIC_ROLES == ("heading", "text", "image", "code", "panel")


def test_an_empty_layout_is_a_white_card_on_a_transparent_page() -> None:
    pixmap = sc.schematic_preview([], SIZE)

    assert _pixel(pixmap, 104, 64) == "#ffffff"
    assert pixmap.toImage().pixelColor(0, 0).alpha() == 0


def test_image_code_and_panel_regions_fill_with_their_colours() -> None:
    image = sc.SchematicRegion("image", (0, 0, 40, 40))
    code = sc.SchematicRegion("code", (50, 0, 50, 40))
    panel = sc.SchematicRegion("panel", (0, 50, 100, 50))
    pixmap = sc.schematic_preview([image, code, panel], SIZE)

    assert _pixel(pixmap, *_centre(image)) == sc.PANEL.name()
    assert _pixel(pixmap, *_centre(code)) == sc.PANEL_DARK.name()
    x, y = _centre(panel)
    assert _pixel(pixmap, x, y + 20) == sc.MUTED.name()


def test_a_heading_paints_an_accent_bar_and_text_paints_bars() -> None:
    heading = sc.SchematicRegion("heading", (0, 0, 100, 10))
    text = sc.SchematicRegion("text", (0, 30, 100, 60))
    pixmap = sc.schematic_preview([heading, text], SIZE)

    assert _pixel(pixmap, 20, 3 + 6 + 2) == sc.ACCENT.name()
    first_bar_y = int(3 + 6 + (128 - 18) * 0.30) + 1
    assert _pixel(pixmap, 30, first_bar_y) == sc.INK.name()


def test_a_short_text_region_still_draws_one_bar() -> None:
    text = sc.SchematicRegion("text", (0, 0, 100, 2))
    pixmap = sc.schematic_preview([text], SIZE)

    assert _pixel(pixmap, 20, 3 + 6 + 1) == sc.INK.name()


def test_an_unknown_role_is_refused_by_name() -> None:
    with pytest.raises(sc.SchematicError, match="'chart'"):
        sc.schematic_preview([sc.SchematicRegion("chart", (0, 0, 10, 10))])
