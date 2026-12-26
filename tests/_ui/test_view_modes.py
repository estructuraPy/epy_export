"""The source / split / preview switch of the editor applications."""

from __future__ import annotations

import uuid
from collections.abc import Iterator

import pytest
from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import (
    QApplication,
    QLabel,
    QMainWindow,
    QMenu,
    QPlainTextEdit,
    QSplitter,
    QToolBar,
    QWidget,
)
from shiboken6 import delete

from epy_export._core._identities import ORGANIZATION
from epy_export._core._loaders import read_setting
from epy_export._ui.view_modes import (
    PREVIEW_VIEW,
    SOURCE_VIEW,
    SPLIT_VIEW,
    ViewModes,
)


@pytest.fixture
def app_name() -> Iterator[str]:
    """Return a settings name of its own and clear it afterwards."""
    name = f"view_modes_test_{uuid.uuid4().hex}"
    yield name
    QSettings(ORGANIZATION, name).clear()


@pytest.fixture
def window(qt_session_app: QApplication) -> Iterator[QMainWindow]:
    """Return a shown window holding a source / preview splitter."""
    main = QMainWindow()
    split = QSplitter(main)
    split.addWidget(QPlainTextEdit(split))
    split.addWidget(QLabel("preview", split))
    main.setCentralWidget(split)
    main.show()
    yield main
    main.close()


def _panes(window: QMainWindow) -> tuple[QPlainTextEdit, QLabel]:
    editor = window.findChild(QPlainTextEdit)
    preview = window.findChild(QLabel)
    assert editor is not None and preview is not None
    return editor, preview


def _modes(window: QWidget, name: str, language: str = "en") -> ViewModes:
    return ViewModes(name, lambda: language, window)


def test_starts_split_and_editable(window: QMainWindow, app_name: str) -> None:
    modes = _modes(window, app_name)
    editor, preview = _panes(window)
    modes.attach(editor, preview)

    assert modes.mode == SPLIT_VIEW
    assert editor.isVisible() and preview.isVisible()
    assert not editor.isReadOnly()
    assert modes.action(SPLIT_VIEW).isChecked()


@pytest.mark.parametrize(
    ("mode", "editor_shown", "preview_shown", "read_only"),
    [
        (SOURCE_VIEW, True, False, False),
        (SPLIT_VIEW, True, True, False),
        (PREVIEW_VIEW, False, True, True),
    ],
)
def test_each_mode_shows_its_panes(
    window: QMainWindow,
    app_name: str,
    mode: str,
    editor_shown: bool,
    preview_shown: bool,
    read_only: bool,
) -> None:
    modes = _modes(window, app_name)
    editor, preview = _panes(window)
    modes.attach(editor, preview)
    seen: list[str] = []
    modes.modeChanged.connect(seen.append)

    modes.action(mode).trigger()

    assert editor.isVisible() is editor_shown
    assert preview.isVisible() is preview_shown
    assert editor.isReadOnly() is read_only
    assert seen == [mode]


def test_read_mode_disables_guarded_controls(
    window: QMainWindow, app_name: str
) -> None:
    modes = _modes(window, app_name)
    bold = QAction("Bold", window)
    modes.guard(bold)
    assert bold.isEnabled()

    modes.set_mode(PREVIEW_VIEW)
    late = QAction("Italic", window)
    modes.guard(late)
    assert not bold.isEnabled() and not late.isEnabled()

    modes.set_mode(SPLIT_VIEW)
    assert bold.isEnabled() and late.isEnabled()


def test_read_mode_disables_the_actions_of_editing_menus(
    window: QMainWindow, app_name: str
) -> None:
    modes = _modes(window, app_name)
    menu = QMenu(window)
    gone = QAction("Gone", window)
    modes.guard(gone)
    delete(gone)
    bold = menu.addAction("Bold")
    separator = menu.addSeparator()
    heading = menu.addMenu("Heading").addAction("Heading 1")

    modes.guard_menus(menu)
    modes.set_mode(PREVIEW_VIEW)

    assert not bold.isEnabled() and not heading.isEnabled()
    assert separator.isEnabled()


def test_a_read_only_source_stays_read_only(
    window: QMainWindow, app_name: str
) -> None:
    modes = _modes(window, app_name)
    editor, preview = _panes(window)
    editor.setReadOnly(True)
    modes.attach(editor, preview)

    modes.set_mode(PREVIEW_VIEW)
    modes.set_mode(SPLIT_VIEW)

    assert editor.isReadOnly()


def test_a_source_without_read_only_is_hidden(
    window: QMainWindow, app_name: str
) -> None:
    modes = _modes(window, app_name)
    _editor, preview = _panes(window)
    source = QLabel("source", window)
    modes.attach(source, preview)

    modes.set_mode(PREVIEW_VIEW)

    assert not source.isVisible()


def test_mode_is_kept_per_application(
    window: QMainWindow, app_name: str
) -> None:
    _modes(window, app_name).set_mode(PREVIEW_VIEW)

    assert _modes(window, app_name).mode == PREVIEW_VIEW
    other = f"{app_name}_other"
    assert _modes(window, other).mode == SPLIT_VIEW
    QSettings(ORGANIZATION, other).clear()


def test_attaching_twice_and_closed_tabs(
    window: QMainWindow, app_name: str
) -> None:
    modes = _modes(window, app_name)
    editor, preview = _panes(window)
    closed = QPlainTextEdit()
    closed_view = QLabel()
    modes.attach(closed, closed_view)
    modes.attach(editor, preview)
    modes.attach(editor, preview)
    delete(closed)

    modes.set_mode(PREVIEW_VIEW)

    assert not editor.isVisible()


def test_toolbar_and_shortcuts(window: QMainWindow, app_name: str) -> None:
    modes = _modes(window, app_name)
    bar = QToolBar(window)

    modes.add_to(bar)

    assert [a.shortcut().toString() for a in bar.actions()] == [
        "F6",
        "F7",
        "F8",
    ]
    assert set(bar.actions()) <= set(window.actions())


def test_labels_follow_the_language(
    window: QMainWindow, app_name: str
) -> None:
    language = ["en"]
    modes = ViewModes(app_name, lambda: language[0], window)
    assert modes.action(PREVIEW_VIEW).text() == "Read mode"

    language[0] = "es"
    modes.retranslate()

    assert modes.action(PREVIEW_VIEW).text() == "Modo lectura"
    assert modes.action(SOURCE_VIEW).text() == "Solo fuente"
    assert "edición" in modes.action(PREVIEW_VIEW).toolTip()


def test_every_declared_mode_has_both_languages() -> None:
    modes = read_setting("view_modes")["modes"]

    assert list(modes) == [SOURCE_VIEW, SPLIT_VIEW, PREVIEW_VIEW]
    for declared in modes.values():
        assert all(declared[key] for key in ("es", "en", "tip_es", "tip_en"))


def test_an_unknown_mode_is_refused(
    window: QMainWindow, app_name: str
) -> None:
    modes = _modes(window, app_name)

    with pytest.raises(ValueError, match="'full'"):
        modes.set_mode("full")

    QSettings(ORGANIZATION, app_name).setValue("view_mode", "full")
    with pytest.raises(ValueError, match="'full'"):
        _modes(window, app_name)
