"""The thumbnail gallery: grid, names, keyboard, signals and refusals."""

from __future__ import annotations

import pytest

from epy_export._core._runtime import pin_system_icu

pin_system_icu()

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QApplication, QListWidget  # noqa: E402

from epy_export._core._style import _appearance as ap  # noqa: E402
from epy_export._ui.appearance_gallery import AppearanceGallery  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    return QApplication.instance() or QApplication([])


def test_the_identity_gallery_shows_every_identity_as_a_thumbnail() -> None:
    gallery = AppearanceGallery("identity", language="es")
    assert gallery.axis == "identity"
    assert gallery.ids() == ap.identity_ids()
    assert gallery.viewMode() == QListWidget.ViewMode.IconMode
    for row, identity in enumerate(ap.identity_ids()):
        item = gallery.item(row)
        assert item.text() == ap.label("identity", identity, "es")
        assert not item.icon().isNull()
    assert gallery.item(0).text() == "Académico"


def test_the_format_gallery_shows_every_page_format_in_english() -> None:
    gallery = AppearanceGallery("format", language="en", size=QSize(60, 80))
    assert gallery.ids() == ap.format_ids()
    assert gallery.iconSize() == QSize(60, 80)
    assert {gallery.item(r).text() for r in range(gallery.count())} >= {
        "Comic",
        "Letter",
        "Memo",
    }


def test_the_first_item_is_selected_unless_an_id_is_asked() -> None:
    assert AppearanceGallery("format").current_id() == ap.format_ids()[0]
    assert (
        AppearanceGallery("format", current_id="memo").current_id() == "memo"
    )


def test_selecting_emits_the_id_not_the_name() -> None:
    gallery = AppearanceGallery("format", language="es")
    seen: list[str] = []
    gallery.chosen.connect(seen.append)
    gallery.set_current_id("quotation")
    assert seen == ["quotation"]
    assert gallery.current_id() == "quotation"


def test_the_arrow_keys_move_the_choice() -> None:
    gallery = AppearanceGallery("identity")
    gallery.show()
    gallery.setFocus()
    seen: list[str] = []
    gallery.chosen.connect(seen.append)
    QTest.keyClick(gallery, Qt.Key.Key_Right)
    QTest.keyClick(gallery, Qt.Key.Key_End)
    assert seen[0] == ap.identity_ids()[1]
    assert gallery.current_id() == ap.identity_ids()[-1]
    gallery.hide()


def test_activating_emits_the_activated_id() -> None:
    gallery = AppearanceGallery("format", current_id="letter")
    seen: list[str] = []
    gallery.activated_id.connect(seen.append)
    gallery.itemActivated.emit(gallery.currentItem())
    assert seen == ["letter"]


def test_no_current_item_emits_nothing() -> None:
    gallery = AppearanceGallery("format")
    seen: list[str] = []
    gallery.chosen.connect(seen.append)
    gallery._emit_chosen(None)
    assert seen == []


def test_refusals_name_the_axis_the_id_or_the_language() -> None:
    with pytest.raises(ap.AppearanceError, match="unknown axis 'colour'"):
        AppearanceGallery("colour")
    with pytest.raises(ap.AppearanceError, match="unknown format 'nope'"):
        AppearanceGallery("format", current_id="nope")
    with pytest.raises(ap.AppearanceError, match="unknown language 'fr'"):
        AppearanceGallery("format", language="fr")
    gallery = AppearanceGallery("identity")
    with pytest.raises(ap.AppearanceError, match="unknown identity 'nope'"):
        gallery.set_current_id("nope")
