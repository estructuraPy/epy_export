"""The branding image an About dialog loads from its media package."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import QApplication

from epy_export._ui._branding import load_branding_pixmap


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def media(tmp_path: Path, monkeypatch, qapp) -> str:
    """A media package holding one real image and one unreadable one."""
    package = tmp_path / "branding_media_for_tests"
    package.mkdir()
    (package / "__init__.py").write_text("", encoding="utf-8")
    pixmap = QPixmap(8, 6)
    pixmap.fill()
    assert pixmap.save(str(package / "logo.png"))
    (package / "broken.png").write_bytes(b"not an image")
    monkeypatch.syspath_prepend(str(tmp_path))
    return "branding_media_for_tests"


def test_a_bundled_image_is_loaded(media) -> None:
    pixmap = load_branding_pixmap(media, "logo.png")
    assert (pixmap.width(), pixmap.height()) == (8, 6)


def test_a_missing_image_is_named(media) -> None:
    with pytest.raises(FileNotFoundError):
        load_branding_pixmap(media, "does_not_exist.png")


def test_an_unreadable_image_is_refused(media) -> None:
    with pytest.raises(ValueError, match="not a readable image"):
        load_branding_pixmap(media, "broken.png")
