"""Load an application's bundled branding image for its About dialog."""

from __future__ import annotations

import importlib.resources

from PySide6.QtGui import QPixmap

__all__ = ["load_branding_pixmap"]


def load_branding_pixmap(media_package: str, name: str) -> QPixmap:
    """Load a branding image by filename and return a QPixmap.

    Reads bytes via ``importlib.resources`` so the image is accessible both
    from a source install and from a frozen (zip-backed) build.

    Args:
        media_package: The application's media package, for example
            ``"epy_papers._config._media"``.
        name: Filename inside it, e.g. ``"epy_papers.png"``.

    Returns:
        A :class:`~PySide6.QtGui.QPixmap` loaded from the embedded bytes.

    Raises:
        FileNotFoundError: the image is not bundled in the package.
        ValueError: the bundled bytes are not a readable image.
    """
    data = (importlib.resources.files(media_package) / name).read_bytes()
    pixmap = QPixmap()
    if not pixmap.loadFromData(data):
        raise ValueError(f"{media_package}/{name} is not a readable image")
    return pixmap
