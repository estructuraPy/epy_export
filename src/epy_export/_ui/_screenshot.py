"""Grab a laid-out widget to a PNG, for the user-manual screenshot scripts."""

from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QElapsedTimer, QEventLoop, Qt
from PySide6.QtWidgets import QApplication, QWidget

__all__ = ["grab_widget", "pump"]


def pump(app: QApplication, ms: int) -> None:
    """Spin the event loop for ``ms`` so async painting/rendering settles."""
    timer = QElapsedTimer()
    timer.start()
    while timer.elapsed() < ms:
        app.processEvents(QEventLoop.ProcessEventsFlag.AllEvents, 50)


def grab_widget(
    app: QApplication, widget: QWidget, path: Path, settle: int
) -> str:
    """Lay a widget out offscreen, let it settle, then save a grab.

    Returns:
        One line describing the file written (name, pixel size, bytes).
    """
    widget.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen, True)
    widget.show()
    pump(app, settle)
    pix = widget.grab()
    path.parent.mkdir(parents=True, exist_ok=True)
    pix.save(str(path))
    size = path.stat().st_size if path.exists() else 0
    return f"  {path.name:32s} {pix.width()}x{pix.height()}  {size:,} B"
