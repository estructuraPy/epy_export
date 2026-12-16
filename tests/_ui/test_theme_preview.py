"""The live preview page of the theme editor."""

from __future__ import annotations

import pytest

from epy_export._core._runtime import pin_system_icu

pin_system_icu()

from PySide6.QtWidgets import QApplication  # noqa: E402

from epy_export._ui import _theme  # noqa: E402
from epy_export._ui._theme_preview import (  # noqa: E402
    ThemePreview,
    preview_html,
)


@pytest.fixture(scope="module")
def qt_app():
    """One offscreen QApplication for this file."""
    return QApplication.instance() or QApplication([])


def _typography() -> dict:
    scales = {
        role: {"size": 11.0, "weight": 400}
        for role in ("h1", "h2", "h3", "h4", "h5", "h6", "text", "caption")
    }
    scales["h1"] = {"size": 31.0, "weight": 700}
    return {
        "fonts": {"text": "Aptos Mono", "code": "Fira Code"},
        "scales": scales,
        "heading_color": "#aa0000",
        "mark_color": "#00aa00",
    }


def _callouts() -> dict:
    return {"note": {"bg": "#123456", "border": "#654321"}}


def test_the_palette_alone_paints_page_heading_callout_and_code() -> None:
    colors = _theme.palette("technical")
    html = preview_html("en", colors, None, None)
    assert colors["surface"] in html
    assert colors["text"] in html
    assert f"color:{colors['primary']}" in html
    assert f"border-left:4px solid {colors['accent']}" in html
    assert "Heading" in html


def test_typography_and_callouts_restyle_the_page() -> None:
    html = preview_html(
        "es", _theme.palette("technical"), _typography(), _callouts()
    )
    assert "font-size:31.0pt" in html
    assert "#aa0000" in html
    assert "Aptos Mono" in html and "Fira Code" in html
    assert "background:#123456" in html
    assert "border-left:4px solid #654321" in html
    assert "Título" in html


def test_an_unknown_language_is_refused_by_name() -> None:
    with pytest.raises(ValueError, match="'fr'"):
        preview_html("fr", _theme.palette("technical"), None, None)


def test_the_pane_shows_the_page(qt_app: object) -> None:
    pane = ThemePreview("en")
    try:
        pane.show_theme(_theme.palette("technical"), None, None)
        assert "Heading" in pane.toPlainText()
    finally:
        pane.deleteLater()
