"""The optional editor sections report ``None`` while switched off."""

from __future__ import annotations

import os

import pytest

from epy_export._ui import _theme_blocks


@pytest.fixture(scope="module")
def qt_app() -> object:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    return QApplication.instance() or QApplication([])


@pytest.mark.parametrize("language", ["en", "es"])
def test_each_section_is_off_until_checked(
    qt_app: object, language: str
) -> None:
    for group in (
        _theme_blocks.TypographyGroup(language),
        _theme_blocks.CalloutsGroup(language),
    ):
        assert group.values() is None
        assert not group.body().isVisibleTo(group)
        group.setChecked(True)
        assert group.body().isVisibleTo(group)
        group.deleteLater()
