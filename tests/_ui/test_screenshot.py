"""Grabbing a laid-out widget to a PNG."""

from __future__ import annotations

from pathlib import Path

import pytest
from PySide6.QtWidgets import QApplication, QLabel

from epy_export._ui import _screenshot


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_pump_returns_after_the_settle_time(qapp) -> None:
    _screenshot.pump(qapp, 5)


def test_a_widget_is_grabbed_to_a_png(qapp, tmp_path: Path) -> None:
    label = QLabel("figure")
    label.resize(80, 30)
    target = tmp_path / "shots" / "label.png"
    line = _screenshot.grab_widget(qapp, label, target, 5)
    assert target.is_file()
    assert "label.png" in line
    assert "B" in line
