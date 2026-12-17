"""Apply a theme's Qt palette to the running application.

The four applications carry the same ``qt_palette`` mapping
(``QPalette.ColorRole`` name to hex colour) on their themes; applying it
is the same in all of them, so it lives here once.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

from PySide6.QtGui import QColor, QFont, QPalette

__all__ = ["apply_qt_palette"]

_PREFERRED_CHROME_FONT = "Segoe UI Variable Text"
_CHROME_FONT = "Segoe UI"
_CHROME_POINT_SIZE = 10


def apply_qt_palette(app: Any, qt_palette: Mapping[str, str]) -> None:
    """Apply ``qt_palette`` and the Fluent-style chrome font to ``app``.

    Args:
        app: The running ``QApplication``.
        qt_palette: ``QPalette.ColorRole`` name to ``#RRGGBB``; a name that
            is not a role of the installed Qt is skipped.
    """
    app.setStyle("Fusion")
    # Fluent-style typography: a clean system sans for the chrome. The
    # editor keeps its own monospace font (set explicitly per widget).
    chrome_font = QFont(_PREFERRED_CHROME_FONT)
    if "segoe ui variable" not in chrome_font.family().lower():
        chrome_font = QFont(_CHROME_FONT)
    chrome_font.setPointSize(_CHROME_POINT_SIZE)
    app.setFont(chrome_font)
    palette = QPalette()
    for role_name, hex_color in qt_palette.items():
        role = getattr(QPalette.ColorRole, role_name, None)
        if role is None:
            continue
        palette.setColor(role, QColor(hex_color))
    app.setPalette(palette)
