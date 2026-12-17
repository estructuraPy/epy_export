"""The Qt palette and chrome font applied to the running application."""

from __future__ import annotations

import pytest
from PySide6.QtGui import QPalette
from PySide6.QtWidgets import QApplication

from epy_export._ui import _chrome_palette
from epy_export._ui._chrome_palette import apply_qt_palette


def test_the_palette_roles_are_painted_and_unknown_roles_skipped(
    qt_session_app: QApplication,
) -> None:
    before_style = qt_session_app.style().objectName()
    before_font = qt_session_app.font()
    before_palette = qt_session_app.palette()
    try:
        apply_qt_palette(
            qt_session_app, {"Window": "#102030", "NotARole": "#ffffff"}
        )

        window = qt_session_app.palette().color(QPalette.ColorRole.Window)
        assert window.name() == "#102030"
        assert qt_session_app.font().pointSize() == 10
        assert qt_session_app.style().objectName().lower() == "fusion"
    finally:
        qt_session_app.setStyle(before_style)
        qt_session_app.setFont(before_font)
        qt_session_app.setPalette(before_palette)


class _Font:
    """A ``QFont`` stand-in that reports a chosen family."""

    families: dict[str, str] = {}

    def __init__(self, name: str) -> None:
        self.asked = name
        self.point = 0

    def family(self) -> str:
        return self.families[self.asked]

    def setPointSize(self, size: int) -> None:  # noqa: N802
        self.point = size


class _App:
    """An application stand-in that records what is applied."""

    def __init__(self) -> None:
        self.font: _Font | None = None

    def setStyle(self, name: str) -> None:  # noqa: N802
        self.style = name

    def setFont(self, font: _Font) -> None:  # noqa: N802
        self.font = font

    def setPalette(self, palette: object) -> None:  # noqa: N802
        self.palette = palette


def test_the_preferred_chrome_font_is_kept_when_it_resolves(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_chrome_palette, "QFont", _Font)
    monkeypatch.setattr(
        _Font,
        "families",
        {"Segoe UI Variable Text": "Segoe UI Variable Text", "Segoe UI": "x"},
    )
    app = _App()

    _chrome_palette.apply_qt_palette(app, {})

    assert app.font is not None
    assert app.font.asked == "Segoe UI Variable Text"
    assert app.font.point == 10


def test_the_plain_segoe_is_used_when_the_variable_font_is_missing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_chrome_palette, "QFont", _Font)
    monkeypatch.setattr(
        _Font,
        "families",
        {"Segoe UI Variable Text": "Arial", "Segoe UI": "Segoe UI"},
    )
    app = _App()

    _chrome_palette.apply_qt_palette(app, {})

    assert app.font is not None
    assert app.font.asked == "Segoe UI"
