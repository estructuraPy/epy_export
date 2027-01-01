"""The thumbnail gallery: grid, names, keyboard, signals and refusals."""

from __future__ import annotations

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from PySide6.QtCore import QSize, Qt  # noqa: E402
from PySide6.QtTest import QTest  # noqa: E402
from PySide6.QtWidgets import QListWidget  # noqa: E402

from epy_export._core._styles import _appearance as ap  # noqa: E402
from epy_export._ui.appearance_gallery import AppearanceGallery  # noqa: E402


@pytest.fixture(scope="module", autouse=True)
def qt_app(qt_session_app):
    return qt_session_app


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


def test_a_caller_declared_label_replaces_the_published_name() -> None:
    gallery = AppearanceGallery(
        "format", language="es", labels={"report": "Página estándar"}
    )

    role = Qt.ItemDataRole.UserRole
    texts = {
        gallery.item(r).data(role): gallery.item(r).text()
        for r in range(gallery.count())
    }
    assert texts["report"] == "Página estándar"
    assert texts["book"] == ap.label("format", "book", "es")
    assert gallery.ids() == ap.format_ids()


def test_a_label_for_an_id_the_gallery_does_not_show_is_refused() -> None:
    with pytest.raises(ap.AppearanceError, match="label for 'zzz'"):
        AppearanceGallery("format", labels={"zzz": "x"})


def _tile(tile_id: str = "my_theme") -> ap.CustomTile:
    return ap.CustomTile(
        tile_id, "Mi tema", "corporate", ("#112233", "#445566", "#FFFFFF")
    )


def test_a_custom_theme_stands_in_the_identity_gallery() -> None:
    gallery = AppearanceGallery(
        "identity",
        language="es",
        custom=[_tile()],
        labels={"my_theme": "Mi tema azul"},
        current_id="my_theme",
    )
    seen: list[str] = []
    gallery.chosen.connect(seen.append)

    assert gallery.ids() == (*ap.identity_ids(), "my_theme")
    assert gallery.current_id() == "my_theme"
    assert gallery.item(gallery.count() - 1).text() == "Mi tema azul"
    assert not gallery.item(gallery.count() - 1).icon().isNull()
    gallery.set_current_id("academic")
    assert seen == ["academic"]


def test_a_custom_tile_without_a_label_override_shows_its_own_label() -> None:
    gallery = AppearanceGallery("identity", custom=[_tile()])

    assert gallery.item(gallery.count() - 1).text() == "Mi tema"


def test_a_custom_tile_needs_the_identity_axis_and_a_free_id() -> None:
    with pytest.raises(ap.AppearanceError, match="identity axis"):
        AppearanceGallery("format", custom=[_tile()])
    with pytest.raises(ap.AppearanceError, match="published identity"):
        AppearanceGallery("identity", custom=[_tile("academic")])


def test_ids_filters_the_catalogue_and_keeps_catalogue_order() -> None:
    catalogue = ap.format_ids()
    asked = (catalogue[2], catalogue[0])
    gallery = AppearanceGallery("format", ids=asked)

    assert gallery.ids() == (catalogue[0], catalogue[2])
    assert gallery.current_id() == catalogue[0]


def test_ids_none_shows_the_whole_catalogue() -> None:
    assert AppearanceGallery("format", ids=None).ids() == ap.format_ids()


def test_ids_may_select_a_shown_current_id_and_keep_custom_tiles() -> None:
    catalogue = ap.identity_ids()
    gallery = AppearanceGallery(
        "identity",
        ids=[catalogue[1]],
        custom=[_tile()],
        current_id=catalogue[1],
    )

    assert gallery.ids() == (catalogue[1], "my_theme")
    assert gallery.current_id() == catalogue[1]
    assert AppearanceGallery(
        "identity", ids=[catalogue[1]], custom=[_tile()], current_id="my_theme"
    ).current_id() == "my_theme"


def test_ids_refuses_empty_unknown_and_hidden_current() -> None:
    catalogue = ap.format_ids()
    with pytest.raises(ap.AppearanceError, match="ids is empty"):
        AppearanceGallery("format", ids=[])
    with pytest.raises(ap.AppearanceError, match="'nope'"):
        AppearanceGallery("format", ids=[catalogue[0], "nope"])
    with pytest.raises(ap.AppearanceError, match=repr(catalogue[1])):
        AppearanceGallery(
            "format", ids=[catalogue[0]], current_id=catalogue[1]
        )


def test_an_identity_without_its_font_is_shown_disabled(monkeypatch) -> None:
    """epy_export#1: one missing licensed font must not stop the gallery."""
    from epy_export._core._styles import _door

    missing = _door.load_layout("corporate")
    resolve = _door.resolve_fonts

    def fake(layout):
        if layout == missing:
            raise _door.asset_error("font 'font_arial_narrow' is not bundled")
        return resolve(layout)

    monkeypatch.setattr(_door, "resolve_fonts", fake)
    # A look drawn by an earlier test is cached and would never ask for fonts.
    ap.identity_look.cache_clear()
    gallery = AppearanceGallery(
        "identity", language="es", ids=["corporate", "academic"]
    )
    broken = gallery.item(gallery.ids().index("corporate"))
    assert not broken.flags() & Qt.ItemFlag.ItemIsEnabled
    assert "no disponible" in broken.text()
    assert "font_arial_narrow" in broken.toolTip()
    assert gallery.current_id() == "academic"
