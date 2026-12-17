"""Tests for ``epy_export._ui.design_block_dialog``."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QDialog, QDialogButtonBox

from epy_export._ui import design_block_dialog as module
from epy_export._ui.design_block_dialog import DesignBlockDialog
from epy_export.epy_suite_connect import SCHEMATIC_ROLES, schematic_preview

_BLOCKS = ("lead", "badge", "card", "cards", "stat", "stats", "timeline")
_LABELS = {"lead": "Lead", "badge": "Badge", "card": "Card"}


class _I18n:
    """A language switch that records what the dialogs ask of it."""

    def __init__(self) -> None:
        self.translated: list[object] = []

    def tr(self, text: str) -> str:
        return text

    def translate_widget(self, root: object) -> None:
        self.translated.append(root)

    def current_language(self) -> str:
        return "en"


I18N = _I18n()


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def test_lists_every_block_it_is_given(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    assert dlg._list.count() == len(_BLOCKS)


def test_first_block_preselected(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    assert dlg.selected_kind() == _BLOCKS[0]


def test_a_block_without_a_label_shows_its_title_case_id(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    assert dlg._list.item(3).text() == "Cards"
    assert dlg._list.item(0).text() == "Lead"


def test_the_dialog_is_translated_once_built(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    assert I18N.translated[-1] is dlg


def test_selected_kind_follows_the_current_row(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    dlg._list.setCurrentRow(2)
    assert dlg.selected_kind() == "card"


def test_selected_kind_is_none_without_a_current_item(qapp):
    dlg = DesignBlockDialog(I18N, (), {})
    assert dlg.selected_kind() is None


def test_accept_and_reject_buttons_close_the_dialog(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    box = dlg.findChild(QDialogButtonBox)
    box.accepted.emit()
    assert dlg.result() == QDialog.DialogCode.Accepted
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    dlg.findChild(QDialogButtonBox).rejected.emit()
    assert dlg.result() == QDialog.DialogCode.Rejected


def test_double_click_accepts(qapp):
    dlg = DesignBlockDialog(I18N, _BLOCKS, _LABELS)
    dlg._list.itemDoubleClicked.emit(dlg._list.item(0))
    assert dlg.result() == QDialog.DialogCode.Accepted


def test_every_region_uses_a_role_the_door_can_paint(qapp):
    for kind, regions in module._BLOCK_REGIONS.items():
        assert regions, kind
        assert {region.role for region in regions} <= set(SCHEMATIC_ROLES)


def test_every_block_is_drawn_at_the_thumbnail_size(qapp):
    for kind, regions in module._BLOCK_REGIONS.items():
        pixmap = schematic_preview(regions, module.LAYOUT_THUMB)
        assert not pixmap.isNull(), kind
        assert pixmap.size() == module.LAYOUT_THUMB
