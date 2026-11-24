"""Open the releases page of one ePy application.

The update action belongs in every app's Help menu.  This module keeps the
URL shape and the Qt call in one place so the applications do not grow a
different notion of where their releases live.
"""

from __future__ import annotations

from typing import Any

__all__ = ["open_releases", "releases_url"]

_REPOSITORY = "https://github.com/estructuraPy"


def releases_url(package: str) -> str:
    """Return the latest-release page for ``package``."""
    name = str(package).strip().strip("/")
    return f"{_REPOSITORY}/{name}/releases/latest"


def open_releases(package: str, parent: Any = None) -> bool:
    """Open the release page in the user's browser.

    Args:
        package: The application's package name, such as ``epy_quoting``.
        parent: Optional widget for the fallback message.

    Returns:
        Whether the browser accepted the URL.
    """
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    from PySide6.QtWidgets import QMessageBox

    url = releases_url(package)
    if QDesktopServices.openUrl(QUrl(url)):
        return True
    if parent is not None:
        QMessageBox.information(
            parent,
            "Updates",
            f"No browser was available. Open this address:\n\n{url}",
        )
    return False
