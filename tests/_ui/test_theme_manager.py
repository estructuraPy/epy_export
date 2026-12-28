"""The shared theme menu, editor, gallery and controller, offscreen.

Every modal is replaced by a stand-in: a test must not wait on a dialog
nobody can close. Widgets stay hidden and are deleted when the test ends.
"""

from __future__ import annotations

import ast
import os
import re
from collections.abc import Iterator
from pathlib import Path

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from PySide6.QtGui import QColor  # noqa: E402
from PySide6.QtWidgets import QDialog, QMenu, QMessageBox  # noqa: E402

from epy_export._ui import _theme, _theme_style, theme_manager  # noqa: E402
from epy_export._ui.theme_store import DoorThemeStore  # noqa: E402


class _Settings:
    """A QSettings stand-in with only the two methods the controller uses."""

    def __init__(self, **values: object) -> None:
        self.values: dict[str, object] = dict(values)

    def value(self, key: str, default: object = None) -> object:
        return self.values.get(key, default)

    def setValue(self, key: str, value: object) -> None:  # noqa: N802
        self.values[key] = value


class _App:
    """A QApplication stand-in that records the stylesheet."""

    def __init__(self) -> None:
        self.sheet = ""

    def setStyleSheet(self, sheet: str) -> None:  # noqa: N802
        self.sheet = sheet

    def styleSheet(self) -> str:  # noqa: N802
        return self.sheet


@pytest.fixture(scope="module")
def qt_app(qt_session_app):
    """One offscreen QApplication for this file."""
    return qt_session_app


@pytest.fixture(autouse=True)
def clean_catalogue(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Iterator[None]:
    """Give every test its own empty custom-theme directory."""
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(tmp_path / "themes"))
    _theme.use_namespace("")
    _theme.reload_user_themes()
    yield
    _theme.use_namespace("")
    _theme.reload_user_themes()


def test_translations_fall_back_and_format() -> None:
    assert (
        theme_manager._tr("es", "saved", name="Tema")
        == "Tema guardado: Tema"
    )
    assert theme_manager._tr("xx", "menu") == "Theme"
    assert theme_manager._tr("es", "not-a-key") == "not-a-key"
    assert theme_manager._tr("es", "editor") == "Editor de temas"


def test_initial_theme_prefers_default_then_stored_then_fallback() -> None:
    chosen = _Settings(theme_default="technical", theme="academic")
    assert theme_manager.initial_theme(chosen) == "technical"
    stored = _Settings(theme_default="gone", theme="academic")
    assert theme_manager.initial_theme(stored) == "academic"
    empty = _Settings(theme_default="gone", theme="also-gone")
    assert theme_manager.initial_theme(empty) == _theme.DEFAULT_THEME


def test_a_theme_swatch_is_drawn_at_the_requested_size(
    qt_app: object,
) -> None:
    swatch = theme_manager.theme_swatch("craft", 40)
    assert swatch.width() == 40
    assert swatch.height() == int(40 * 0.68)


def test_the_editor_opens_on_a_base_theme(qt_app: object) -> None:
    dialog = theme_manager.ThemeEditorDialog(
        base_theme_id="academic", language="en"
    )
    try:
        assert dialog.document_layout() == "academic"
        assert dialog.name_edit.text() == ""
        assert dialog.edit_id() is None
        assert (
            dialog.palette_values()["primary"]
            == _theme.palette("academic")["primary"]
        )
        assert dialog.windowTitle() == "Theme editor"
    finally:
        dialog.deleteLater()


def test_the_editor_opens_on_a_custom_theme(qt_app: object) -> None:
    dialog = theme_manager.ThemeEditorDialog(edit_id="technical")
    try:
        assert dialog.theme_name() == "Technical"
        assert dialog.document_layout() == "technical"
        assert dialog.edit_id() == "technical"
    finally:
        dialog.deleteLater()


def test_the_editor_offers_the_layouts_its_owner_publishes(
    qt_app: object,
) -> None:
    from epy_export import appearances

    dialog = theme_manager.ThemeEditorDialog(base_theme_id="academic")
    try:
        offered = list(dialog.layout_gallery.ids())
        assert offered == list(appearances())
        assert len(offered) == 9
        assert "quotation" not in offered
    finally:
        dialog.deleteLater()


def test_a_chrome_only_theme_carries_no_layout_so_the_editor_starts_new(
    qt_app: object,
) -> None:
    dialog = theme_manager.ThemeEditorDialog(edit_id="craft")
    try:
        assert dialog.document_layout() == "corporate"
    finally:
        dialog.deleteLater()


def test_an_unknown_base_theme_opens_as_corporate(qt_app: object) -> None:
    dialog = theme_manager.ThemeEditorDialog(base_theme_id="not-a-style")
    try:
        assert dialog.document_layout() == "corporate"
    finally:
        dialog.deleteLater()


def test_picking_a_colour_repaints_and_cancelling_keeps_it(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = theme_manager.ThemeEditorDialog()
    try:
        monkeypatch.setattr(
            theme_manager.QColorDialog,
            "getColor",
            lambda *_a, **_k: QColor("#112233"),
        )
        dialog._pick("primary")
        assert dialog.palette_values()["primary"] == "#112233"
        assert dialog._buttons["primary"].text() == "#112233"

        monkeypatch.setattr(
            theme_manager.QColorDialog,
            "getColor",
            lambda *_a, **_k: QColor(),
        )
        dialog._pick("accent")
        assert (
            dialog.palette_values()["accent"]
            == _theme.palette(_theme.DEFAULT_THEME)["accent"]
        )
    finally:
        dialog.deleteLater()


def test_the_editor_refuses_an_empty_name_and_a_bad_colour(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    warnings: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *_a, **_k: warnings.append(_a),
    )
    dialog = theme_manager.ThemeEditorDialog()
    try:
        dialog._accept()
        assert len(warnings) == 1
        assert dialog.result() != QDialog.DialogCode.Accepted

        dialog.name_edit.setText("Mine")
        dialog._colors["border"] = "not-a-colour"
        dialog._accept()
        assert len(warnings) == 2

        dialog._colors = dict(_theme.palette("craft"))
        dialog._accept()
        assert dialog.result() == QDialog.DialogCode.Accepted
    finally:
        dialog.deleteLater()


def test_a_short_colour_is_unreadable_so_text_stays_black() -> None:
    assert _theme_style.contrast("#fff") == "#000000"


def test_the_gallery_marks_the_current_theme_and_falls_back(
    qt_app: object,
) -> None:
    gallery = theme_manager.ThemeGalleryDialog(current_id="craft")
    try:
        assert gallery.selected_theme_id() == "craft"
    finally:
        gallery.deleteLater()

    first = theme_manager.ThemeGalleryDialog()
    try:
        assert first.selected_theme_id() == _theme.names()[0]
        first._list.clear()
        assert first.selected_theme_id() is None
    finally:
        first.deleteLater()


def test_the_controller_populates_and_applies_an_action(
    qt_app: object,
) -> None:
    settings = _Settings()
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        settings,  # type: ignore[arg-type]
        key="theme",
        language="en",
        on_apply=applied.append,
        theme_radios=True,
    )
    controller.populate()
    assert controller.menu is None

    menu = QMenu()
    try:
        assert controller.current() == _theme.DEFAULT_THEME
        assert controller.default() == ""
        controller.attach(menu)
        assert menu.title() == "Theme"
        assert set(controller.actions) == set(_theme.names())

        controller.actions["technical"].trigger()
        assert applied == ["technical"]
        assert settings.value("theme") == "technical"
        assert controller.current() == "technical"
        assert (
            os.environ["EPY_SUITE_DOCUMENT_LAYOUT"] == "technical"
        )

        controller.set_default()
        assert settings.value("theme_default") == "technical"
        assert controller.default() == "technical"
        controller.sync()
        assert controller.default_action.isChecked()
        assert controller.actions["technical"].isChecked()

        controller.apply("not-a-theme")
        controller.apply("academic", persist=False)
        assert settings.value("theme") == "technical"
        assert applied[-1] == "academic"
    finally:
        menu.deleteLater()


def test_the_controller_falls_back_to_applying_the_theme_itself(
    qt_app: object,
) -> None:
    app = _App()
    controller = theme_manager.ThemeController(
        app, _Settings(), on_apply=None,  # type: ignore[arg-type]
        theme_radios=True,
    )
    controller.apply("academic", persist=False)
    assert app.sheet == _theme.qss("academic")
    controller.apply_initial()
    assert app.sheet == _theme.qss(_theme.DEFAULT_THEME)


def test_the_controller_adopts_a_namespace_and_the_running_app(
    qt_app: object,
) -> None:
    from PySide6.QtWidgets import QApplication

    controller = theme_manager.ThemeController(
        None,
        _Settings(),  # type: ignore[arg-type]
        namespace="inbox",
        theme_radios=True,
    )
    assert _theme.namespace() == "inbox"
    assert controller.app is QApplication.instance()


def test_browse_applies_the_chosen_theme(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    class _Gallery:
        answer = QDialog.DialogCode.Accepted
        chosen: str | None = "academic"

        def __init__(self, *_a: object, **_k: object) -> None:
            pass

        def exec(self) -> QDialog.DialogCode:
            return self.answer

        def selected_theme_id(self) -> str | None:
            return self.chosen

    monkeypatch.setattr(theme_manager, "ThemeGalleryDialog", _Gallery)
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    controller.browse()
    assert applied == ["academic"]

    _Gallery.answer = QDialog.DialogCode.Rejected
    controller.browse()
    assert applied == ["academic"]

    _Gallery.answer = QDialog.DialogCode.Accepted
    _Gallery.chosen = None
    controller.browse()
    assert applied == ["academic"]


class _Editor:
    """A stand-in editor that answers exactly what a test set."""

    answer: QDialog.DialogCode = QDialog.DialogCode.Accepted
    name = "A new theme"
    colors: dict[str, str] = dict(_theme.palette("craft"))
    layout = "academic"
    current_id: str | None = None
    opened_with: dict[str, object] = {}

    def __init__(self, *_a: object, **kwargs: object) -> None:
        _Editor.opened_with = dict(kwargs)

    def exec(self) -> QDialog.DialogCode:
        return _Editor.answer

    def theme_name(self) -> str:
        return _Editor.name

    def palette_values(self) -> dict[str, str]:
        return dict(_Editor.colors)

    def document_layout(self) -> str:
        return _Editor.layout

    def edit_id(self) -> str | None:
        return _Editor.current_id

    def typography_values(self) -> None:
        return None

    def callouts_values(self) -> None:
        return None


@pytest.fixture()
def editor(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> type[_Editor]:
    """Install the stand-in editor and reset it between tests."""
    _Editor.answer = QDialog.DialogCode.Accepted
    _Editor.name = "A new theme"
    _Editor.colors = dict(_theme.palette("craft"))
    _Editor.layout = "academic"
    _Editor.current_id = None
    _Editor.opened_with = {}
    monkeypatch.setattr(theme_manager, "ThemeEditorDialog", _Editor)
    return _Editor


def test_create_saves_and_applies_the_new_theme(
    editor: type[_Editor],
) -> None:
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    controller.create()
    assert editor.opened_with["base_theme_id"] == _theme.DEFAULT_THEME
    assert editor.opened_with["language"] == "es"
    assert applied == ["a-new-theme"]
    assert _theme.document_layout("a-new-theme") == "academic"


def test_create_stops_when_the_editor_is_cancelled(
    editor: type[_Editor],
) -> None:
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    editor.answer = QDialog.DialogCode.Rejected
    controller.create()
    assert applied == []
    assert "a-new-theme" not in _theme.names()


@pytest.mark.parametrize("error", [ValueError, OSError])
def test_create_reports_a_save_error(
    editor: type[_Editor],
    monkeypatch: pytest.MonkeyPatch,
    error: type[Exception],
) -> None:
    warnings: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *_a, **_k: warnings.append(_a),
    )

    def _fail(*_a: object, **_k: object) -> str:
        raise error("cannot save")

    monkeypatch.setattr(_theme, "save_user_theme", _fail)
    controller = theme_manager.ThemeController(
        _App(), _Settings(),  # type: ignore[arg-type]
        theme_radios=True,
    )
    controller.create()
    assert len(warnings) == 1


def test_edit_stops_when_the_editor_is_cancelled(
    editor: type[_Editor],
) -> None:
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    editor.answer = QDialog.DialogCode.Rejected
    controller.edit()
    assert applied == []
    assert "a-new-theme" not in _theme.names()


def test_edit_clones_a_bundled_theme(
    editor: type[_Editor],
) -> None:
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    controller.edit()
    assert editor.opened_with["base_theme_id"] == _theme.DEFAULT_THEME
    assert editor.opened_with["edit_id"] is None


def test_edit_updates_a_custom_theme(
    editor: type[_Editor],
) -> None:
    theme_id = _theme.save_user_theme(
        "Mine", dict(_theme.palette("craft"))
    )
    editor.name = "Mine again"
    editor.current_id = theme_id
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(theme=theme_id),  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    controller.edit()
    assert editor.opened_with["base_theme_id"] is None
    assert editor.opened_with["edit_id"] == theme_id
    assert applied == [theme_id]


@pytest.mark.parametrize("error", [ValueError, OSError])
def test_edit_reports_a_save_error(
    editor: type[_Editor],
    monkeypatch: pytest.MonkeyPatch,
    error: type[Exception],
) -> None:
    warnings: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda *_a, **_k: warnings.append(_a),
    )

    def _fail(*_a: object, **_k: object) -> str:
        raise error("cannot save")

    monkeypatch.setattr(_theme, "save_user_theme", _fail)
    controller = theme_manager.ThemeController(
        _App(), _Settings(),  # type: ignore[arg-type]
        theme_radios=True,
    )
    controller.edit()
    assert len(warnings) == 1


def test_delete_says_so_when_there_is_nothing_to_delete(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    messages: list[tuple[object, ...]] = []
    monkeypatch.setattr(
        QMessageBox,
        "information",
        lambda *_a, **_k: messages.append(_a),
    )
    controller = theme_manager.ThemeController(
        _App(), _Settings(),  # type: ignore[arg-type]
        theme_radios=True,
    )
    controller.delete()
    assert len(messages) == 1


def test_delete_removes_the_chosen_theme_and_clears_its_settings(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    theme_id = _theme.save_user_theme(
        "Doomed", dict(_theme.palette("craft"))
    )
    settings = _Settings(theme=theme_id, theme_default=theme_id)
    applied: list[str] = []
    monkeypatch.setattr(
        theme_manager.QInputDialog,
        "getItem",
        lambda *_a, **_k: ("Doomed", True),
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_a, **_k: QMessageBox.StandardButton.Yes,
    )
    controller = theme_manager.ThemeController(
        _App(),
        settings,  # type: ignore[arg-type]
        on_apply=applied.append,
        theme_radios=True,
    )
    controller.delete()
    assert theme_id not in _theme.names()
    assert settings.value("theme") == _theme.DEFAULT_THEME
    assert settings.value("theme_default") == ""
    assert applied == [_theme.DEFAULT_THEME]


def test_delete_stops_when_cancelled_or_not_confirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    theme_id = _theme.save_user_theme(
        "Kept", dict(_theme.palette("craft"))
    )
    controller = theme_manager.ThemeController(
        _App(), _Settings(),  # type: ignore[arg-type]
        theme_radios=True,
    )
    monkeypatch.setattr(
        theme_manager.QInputDialog,
        "getItem",
        lambda *_a, **_k: ("", False),
    )
    controller.delete()
    assert theme_id in _theme.names()

    monkeypatch.setattr(
        theme_manager.QInputDialog,
        "getItem",
        lambda *_a, **_k: ("Kept", True),
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_a, **_k: QMessageBox.StandardButton.No,
    )
    controller.delete()
    assert theme_id in _theme.names()


def test_delete_leaves_settings_that_name_another_theme(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    theme_id = _theme.save_user_theme(
        "Other", dict(_theme.palette("craft"))
    )
    settings = _Settings(theme="technical", theme_default="academic")
    monkeypatch.setattr(
        theme_manager.QInputDialog,
        "getItem",
        lambda *_a, **_k: ("Other", True),
    )
    monkeypatch.setattr(
        QMessageBox,
        "question",
        lambda *_a, **_k: QMessageBox.StandardButton.Yes,
    )
    controller = theme_manager.ThemeController(
        _App(),
        settings,  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        theme_radios=True,
    )
    controller.delete()
    assert theme_id not in _theme.names()
    assert settings.value("theme") == "technical"
    assert settings.value("theme_default") == "academic"


def test_set_language_retranslates_an_attached_menu(
    qt_app: object,
) -> None:
    controller = theme_manager.ThemeController(
        _App(), _Settings(),  # type: ignore[arg-type]
        theme_radios=True,
    )
    controller.set_language("en")
    menu = QMenu()
    try:
        controller.attach(menu)
        controller.set_language("es")
        assert menu.title() == "Tema"
        assert set(controller.actions) == set(_theme.names())
    finally:
        menu.deleteLater()


def test_edit_targets_the_theme_it_is_given_not_the_one_in_force(
    editor: type[_Editor],
) -> None:
    mine = _theme.save_user_theme("Mine", dict(_theme.palette("craft")))
    editor.current_id = mine
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=[].append,
        theme_radios=True,
    )

    controller.edit(mine)

    assert editor.opened_with["edit_id"] == mine
    assert editor.opened_with["base_theme_id"] is None


def test_edit_refuses_a_name_that_is_no_theme(editor: type[_Editor]) -> None:
    controller = theme_manager.ThemeController(
        _App(), _Settings(),  # type: ignore[arg-type]
        theme_radios=True,
    )

    with pytest.raises(ValueError, match="'nope' is not a theme"):
        controller.edit("nope")


def test_the_edit_menu_entry_edits_the_theme_in_force(
    editor: type[_Editor], qt_app: object
) -> None:
    from PySide6.QtWidgets import QMenu

    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=[].append,
        theme_radios=True,
    )
    controller.attach(QMenu())
    wanted = theme_manager._tr("es", "edit")
    menu = controller.menu
    assert menu is not None
    entry = next(a for a in menu.actions() if a.text() == wanted)

    entry.trigger()

    assert editor.opened_with["base_theme_id"] == _theme.DEFAULT_THEME


def test_a_theme_thumbnail_exists_for_every_kind_of_theme(
    qt_app: object,
) -> None:
    from PySide6.QtCore import QSize

    mine = _theme.save_user_theme("Mine", dict(_theme.palette("craft")))
    for name in (mine, "corporate", "craft"):
        pixmap = theme_manager.theme_thumbnail(name, QSize(68, 88))
        assert pixmap.size() == QSize(68, 88)
    assert theme_manager.theme_thumbnail("craft").size().width() > 0
    assert (
        theme_manager.theme_thumbnail("craft").toImage()
        != theme_manager.theme_thumbnail("craft_dark").toImage()
    )
    with pytest.raises(ValueError, match="neither a theme"):
        theme_manager.theme_thumbnail("nope")
    assert not theme_manager.theme_swatch("craft").isNull()


def _confirm(monkeypatch: pytest.MonkeyPatch, answer: object) -> list[str]:
    asked: list[str] = []

    def question(*args: object, **_k: object) -> object:
        asked.append(str(args[2]))
        return answer

    monkeypatch.setattr(QMessageBox, "question", question)
    return asked


def test_delete_takes_the_id_of_the_selected_tile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    keep = _theme.save_user_theme("Keep", dict(_theme.palette("craft")))
    doomed = _theme.save_user_theme("Doomed", dict(_theme.palette("craft")))
    asked = _confirm(monkeypatch, QMessageBox.StandardButton.Yes)
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        language="en",
        theme_radios=True,
    )

    controller.delete(doomed)

    assert asked == ["Delete the custom theme Doomed?"]
    assert doomed not in _theme.names()
    assert keep in _theme.names()


def test_delete_by_id_keeps_the_theme_when_not_confirmed(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    kept = _theme.save_user_theme("Kept", dict(_theme.palette("craft")))
    _confirm(monkeypatch, QMessageBox.StandardButton.No)
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        theme_radios=True,
    )
    controller.delete(kept)
    assert kept in _theme.names()


def test_delete_by_id_refuses_unknown_and_built_in_without_asking(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    asked = _confirm(monkeypatch, QMessageBox.StandardButton.Yes)
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        theme_radios=True,
    )
    with pytest.raises(_theme.ThemeError, match="'nope' is not a theme"):
        controller.delete("nope")
    with pytest.raises(_theme.ThemeError, match="built-in theme"):
        controller.delete("craft")
    assert asked == []


def test_the_editor_stores_the_blocks_its_sections_switch_on(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = theme_manager.ThemeEditorDialog(base_theme_id="corporate")
    try:
        assert dialog.typography_values() is None
        assert dialog.callouts_values() is None
        dialog.typography_group.setChecked(True)
        dialog.callouts_group.setChecked(True)
        dialog.layout_gallery.set_current_id("academic")
        typography = dialog.typography_values()
        callouts = dialog.callouts_values()
        assert typography is not None and callouts is not None
        assert set(typography["scales"]) == set(_theme_style.SCALE_ROLES)
        assert typography["fonts"]["text"]
        assert set(callouts) == set(_theme_style.CALLOUT_KINDS)
        # With the sections on, a change of style no longer re-seeds them.
        dialog.layout_gallery.set_current_id("minimal")
        assert dialog.typography_values() == typography
        theme_id = _theme.save_user_theme(
            "Blocks",
            dialog.palette_values(),
            typography=typography,
            callouts=callouts,
        )
        button = dialog.callouts_group._buttons["note"][0]
        monkeypatch.setattr(
            theme_manager.QColorDialog,
            "getColor",
            lambda *_a, **_k: QColor("#123456"),
        )
        from epy_export._ui import _theme_blocks

        monkeypatch.setattr(
            _theme_blocks.QColorDialog,
            "getColor",
            lambda *_a, **_k: QColor("#123456"),
        )
        button.click()
        assert button.color() == "#123456"
        monkeypatch.setattr(
            _theme_blocks.QColorDialog, "getColor", lambda *_a, **_k: QColor()
        )
        button.click()
        assert button.color() == "#123456"
    finally:
        dialog.deleteLater()
    again = theme_manager.ThemeEditorDialog(edit_id=theme_id)
    try:
        assert again.typography_group.isChecked()
        assert again.callouts_group.isChecked()
        assert again.typography_values() == typography
    finally:
        again.deleteLater()


def test_a_style_change_reseeds_the_sections_that_are_off(
    qt_app: object,
) -> None:
    dialog = theme_manager.ThemeEditorDialog(base_theme_id="corporate")
    try:
        dialog.layout_gallery.set_current_id("minimal")
        dialog.typography_group.setChecked(True)
        dialog.callouts_group.setChecked(True)
        typography = dialog.typography_values()
        callouts = dialog.callouts_values()
        assert typography is not None and callouts is not None
        assert typography["fonts"]["text"] == "TeX Gyre Heros"
        assert callouts["note"]["border"] == "#111111"
    finally:
        dialog.deleteLater()


def test_the_editor_preview_restyles_as_the_user_edits(qt_app: object) -> None:
    dialog = theme_manager.ThemeEditorDialog(
        base_theme_id="technical", language="en"
    )
    try:
        before = dialog.preview.toHtml()
        dialog._colors["surface"] = "#102030"
        dialog.refresh_preview()
        assert dialog.preview.toHtml() != before
        dialog.callouts_group.setChecked(True)
        shown = dialog.preview.toHtml()
        dialog.callouts_group._buttons["note"][0].set_color("#ff00aa")
        assert dialog.preview.toHtml() != shown
        assert "#ff00aa" in dialog.preview.toHtml().lower()
    finally:
        dialog.deleteLater()


def test_picking_a_colour_refreshes_the_preview(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    dialog = theme_manager.ThemeEditorDialog(
        base_theme_id="technical", language="en"
    )
    try:
        monkeypatch.setattr(
            theme_manager.QColorDialog,
            "getColor",
            lambda *args: QColor("#0a0b0c"),
        )
        dialog._pick("surface")
        assert "#0a0b0c" in dialog.preview.toHtml().lower()
    finally:
        dialog.deleteLater()


class _MemoryStore:
    """An app's own catalogue: two themes held in a dict, no files."""

    def __init__(self) -> None:
        self.themes: dict[str, dict] = {
            "mine": {
                "name": "Mine",
                "colors": dict(_theme.palette("technical")),
                "layout": "technical",
            }
        }
        self.saved: list[str] = []
        self.deleted: list[str] = []

    def ids(self) -> list[str]:
        return list(self.themes)

    def fallback_id(self) -> str:
        return "mine"

    def display_name(self, theme_id: str) -> str:
        return str(self.themes[theme_id]["name"])

    def palette(self, theme_id: str) -> dict[str, str]:
        return dict(self.themes[theme_id]["colors"])

    def document_layout(self, theme_id: str) -> str:
        return str(self.themes[theme_id]["layout"])

    def is_custom(self, theme_id: str) -> bool:
        return True

    def custom_ids(self) -> list[str]:
        return list(self.themes)

    def stored(self, theme_id: str) -> None:
        return None

    def save(
        self, name, colors, *, theme_id, document_layout, typography, callouts
    ) -> str:
        chosen = theme_id or name.lower()
        self.themes[chosen] = {
            "name": name,
            "colors": colors,
            "layout": document_layout,
        }
        self.saved.append(chosen)
        return chosen

    def delete(self, theme_id: str) -> None:
        del self.themes[theme_id]
        self.deleted.append(theme_id)


def test_the_controller_keeps_themes_in_the_app_supplied_store(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    store = _MemoryStore()
    applied: list[str] = []
    settings = _Settings()
    controller = theme_manager.ThemeController(
        _App(),
        settings,  # type: ignore[arg-type]
        language="en",
        on_apply=applied.append,
        store=store,
        theme_radios=True,
    )
    menu = QMenu()
    try:
        controller.attach(menu)
        assert list(controller.actions) == ["mine"]
        assert controller.current() == "mine"
        monkeypatch.setattr(
            theme_manager.ThemeEditorDialog,
            "exec",
            lambda self: QDialog.DialogCode.Accepted,
        )
        monkeypatch.setattr(
            theme_manager.ThemeEditorDialog,
            "theme_name",
            lambda self: "Second",
        )
        controller.create()
        assert store.saved == ["second"]
        assert applied[-1] == "second"
        assert settings.value("theme") == "second"
        _confirm(monkeypatch, QMessageBox.StandardButton.Yes)
        controller.delete("second")
        assert store.deleted == ["second"]
        assert settings.value("theme") == "mine"
        assert _theme.user_theme_ids() == set()
    finally:
        menu.deleteLater()


def test_the_controller_offers_only_the_ids_of_a_filtered_door_store(
    qt_app: object,
) -> None:
    document = [n for n in _theme.names() if not n.startswith("craft")]
    applied: list[str] = []
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(theme="craft"),  # type: ignore[arg-type]
        on_apply=applied.append,
        store=DoorThemeStore(document),
        theme_radios=True,
    )
    menu = QMenu()
    try:
        controller.attach(menu)
        assert set(controller.actions) == set(document)
        assert controller.current() == document[0]
        controller.apply("craft")
        assert applied == []
        with pytest.raises(ValueError, match="'craft' is not a theme"):
            controller.edit("craft")
    finally:
        menu.deleteLater()


class _DefaultsStore(_MemoryStore):
    """A store that owns one default of its own beside the theme."""

    def __init__(self) -> None:
        super().__init__()
        self.page_format = "letter"

    def extra_defaults(self) -> dict[str, str]:
        return {"page_format_default": self.page_format}


def test_set_default_also_stores_the_defaults_the_store_owns(
    qt_app: object,
) -> None:
    store = _DefaultsStore()
    settings = _Settings()
    controller = theme_manager.ThemeController(
        _App(),
        settings,  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        store=store,
        theme_radios=True,
    )

    controller.set_default()

    assert settings.value("theme_default") == "mine"
    assert settings.value("page_format_default") == "letter"


def test_set_default_stores_only_the_theme_for_a_store_without_extras(
    qt_app: object,
) -> None:
    settings = _Settings()
    controller = theme_manager.ThemeController(
        _App(),
        settings,  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        store=_MemoryStore(),
        theme_radios=True,
    )

    controller.set_default()

    assert settings.values == {"theme_default": "mine"}


def test_the_actions_the_app_keeps_survive_every_rebuild(
    qt_app: object,
) -> None:
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        store=_MemoryStore(),
        theme_radios=True,
    )
    menu = QMenu()
    try:
        gallery = menu.addAction("Gallery")
        page = menu.addAction("Page format")
        controller.attach(menu, keep=[gallery, page])
        first = [a.text() for a in menu.actions() if a.text()]
        controller.set_language("es")
        second = [a.text() for a in menu.actions() if a.text()]

        assert first[:3] == ["Gallery", "Page format", "Mine"]
        assert second[:3] == ["Gallery", "Page format", "Mine"]
        assert menu.actions().count(gallery) == 1
        assert menu.actions().count(page) == 1
        assert second.count("Mine") == 1
    finally:
        menu.deleteLater()


def test_without_the_radio_list_the_menu_shows_no_theme_entries(
    qt_app: object,
) -> None:
    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        language="en",
        store=_MemoryStore(),
        theme_radios=False,
    )
    menu = QMenu()
    try:
        controller.attach(menu)

        assert controller.actions == {}
        assert "Mine" not in [a.text() for a in menu.actions()]
        assert any(a.text() == "Browse themes..." for a in menu.actions())
        controller.sync()
    finally:
        menu.deleteLater()


def test_the_controller_requires_the_radio_choice_to_be_declared(
    qt_app: object,
) -> None:
    with pytest.raises(TypeError, match="theme_radios"):
        theme_manager.ThemeController(  # type: ignore[call-arg]
            _App(),
            _Settings(),  # type: ignore[arg-type]
            on_apply=lambda _name: None,
        )


def test_the_startup_theme_honours_a_default_the_store_offers() -> None:
    store = _MemoryStore()
    store.themes["tailor"] = dict(store.themes["mine"], name="Tailor")

    chosen = theme_manager.initial_theme(
        _Settings(theme_default="tailor"), store=store
    )
    stored = theme_manager.initial_theme(
        _Settings(theme="tailor"), store=store
    )
    empty = theme_manager.initial_theme(_Settings(), store=store)
    foreign = theme_manager.initial_theme(
        _Settings(theme_default="technical"), store=store
    )

    assert (chosen, stored) == ("tailor", "tailor")
    assert empty == foreign == store.fallback_id()


def test_the_contrast_and_dump_helpers_are_the_door_s_own() -> None:
    from epy_export import epy_suite_connect as door

    assert door.contrast is _theme_style.contrast
    assert door.dump_theme is _theme_style.dump_theme
    assert door.DefaultsOwner is theme_manager.DefaultsOwner
    assert door.contrast("#000000") == "#ffffff"
    assert door.dump_theme({"colors": {"a": "#fff", "b": "#000"}}) == (
        '{\n  "colors": {"a": "#fff", "b": "#000"}\n}\n'
    )


def test_an_action_of_another_owner_leaves_the_menu_without_being_deleted(
    qt_app: object,
) -> None:
    from PySide6.QtGui import QAction

    controller = theme_manager.ThemeController(
        _App(),
        _Settings(),  # type: ignore[arg-type]
        on_apply=lambda _name: None,
        store=_MemoryStore(),
        theme_radios=True,
    )
    menu = QMenu()
    foreign = QAction("Foreign")
    try:
        menu.addAction(foreign)
        controller.attach(menu)

        assert foreign not in menu.actions()
        assert foreign.text() == "Foreign"
    finally:
        menu.deleteLater()


# Owner rule: no spelling mistakes in any UI string, accents included. The
# Spanish tables of the shared UI live inline in ``epy_export._ui``; this
# scan fails on an unaccented spelling of a Spanish word that needs one.
_UNACCENTED_FORMS = frozenset(
    {
        "analisis", "aqui", "articulo", "atras", "calculo",
        "capitulo", "codigo", "composicion", "configuracion",
        "decision", "descripcion", "diseno", "disenar", "dialogo",
        "dialogos", "edicion", "exportacion", "grafico", "graficos",
        "guia", "indice", "informacion", "metrica", "metricas",
        "numero", "opcion", "pagina", "paginas", "presentacion",
        "seccion", "tambien", "tecnica", "tecnico", "titulo",
        "titulos", "ultimo", "ultima", "validacion",
    }
)  # fmt: skip
_PLACEHOLDER = re.compile(r"\{[^}]*\}")
_WORD = re.compile(r"[^\W\d_]+")
_LOST_ACCENT = re.compile(r"[A-Za-z]\?[A-Za-z]|\ufffd")


def test_spanish_ui_strings_have_no_unaccented_forms() -> None:
    offenders: dict[str, list[str]] = {}
    for module in sorted(Path(theme_manager.__file__).parent.glob("*.py")):
        tree = ast.parse(module.read_text(encoding="utf-8"))
        docstrings = {
            id(node.body[0].value)
            for node in ast.walk(tree)
            if isinstance(node, (ast.Module, ast.ClassDef, ast.FunctionDef))
            and node.body
            and isinstance(node.body[0], ast.Expr)
        }
        for node in ast.walk(tree):
            if not isinstance(node, ast.Constant) or id(node) in docstrings:
                continue
            if not isinstance(node.value, str):
                continue
            text = _PLACEHOLDER.sub(" ", node.value)
            words = {w.lower() for w in _WORD.findall(text)}
            bad = sorted(words & _UNACCENTED_FORMS)
            if _LOST_ACCENT.search(node.value):
                bad.append("?")
            if bad:
                offenders[f"{module.name}: {text[:40]}"] = bad
    assert offenders == {}
