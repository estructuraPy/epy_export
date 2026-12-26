"""The main-window behaviour the editor applications share."""

from __future__ import annotations

import uuid
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

I18N = SimpleNamespace(tr=lambda text: text, current_language=lambda: "en")


@pytest.fixture(scope="module")
def qt_app(qt_session_app):
    """The session's offscreen QApplication."""
    return qt_session_app


@pytest.fixture
def parts(qt_app):
    """Window and tab classes built on the mixin."""
    from PySide6.QtCore import QSettings, QTimer
    from PySide6.QtGui import QAction
    from PySide6.QtWidgets import (
        QMainWindow,
        QPlainTextEdit,
        QTabWidget,
        QWidget,
    )

    from epy_export._ui.editor_window import EditorWindowMixin

    class Tab(QWidget):
        def __init__(self, path: Path | None = None, text: str = "") -> None:
            super().__init__()
            self.path = path
            self.dirty = False
            self.editor = QPlainTextEdit()
            self.editor.setPlainText(text)
            self.cleaned = 0
            self.saved = True
            self.initial: list[tuple[str, Any]] = []

        def title(self) -> str:
            return self.path.name if self.path else "Untitled"

        def text(self) -> str:
            return self.editor.toPlainText()

        def load_file(self, path: Path) -> None:
            self.path = path
            self.editor.setPlainText(path.read_text(encoding="utf-8"))

        def set_initial_text(self, text: str, path: Any = None) -> None:
            self.initial.append((text, path))

        def cleanup_preview_tmp(self) -> None:
            self.cleaned += 1

        def save(self) -> bool:
            return self.saved

        def bold(self, *args: object) -> None:
            self.calls = args

    class Window(EditorWindowMixin, QMainWindow):
        _app_name = "epy_demo"
        _extensions = {".md"}
        _i18n = I18N
        _tab_class = Tab

        def __init__(self) -> None:
            super().__init__()
            self.tabs = QTabWidget()
            self.setCentralWidget(self.tabs)
            self._toolbar_buttons: list[Any] = []
            self._settings = QSettings("epy_export_tests", "editor_window")
            self._autosave_timer = QTimer(self)
            self.act_autosave = QAction("Autosave", self)
            self.act_autosave.setCheckable(True)
            self._exports_in_flight = 0
            self.opened: list[Path] = []
            self.welcomed = 0
            self.saved_ok = True
            self.manual: str | Exception = "manual body"
            self.applied: list[str] = []
            self.templates_saved = 0

        def _create_tab(self) -> Tab:
            tab = Tab()
            self.tabs.addTab(tab, "x")
            return tab

        def _current_tab(self) -> Tab | None:
            widget = self.tabs.currentWidget()
            return widget if isinstance(widget, Tab) else None

        def _save_current(self) -> bool:
            return self.saved_ok

        def _guide_context(self) -> dict[str, object]:
            return {"guide": "step"}

        def _open_welcome_tab(self) -> None:
            self.welcomed += 1

        def _save_template(self) -> None:
            self.templates_saved += 1

        def _apply_template(self, name: str) -> None:
            self.applied.append(name)

        def open_path(self, path: Path) -> None:
            self.opened.append(path)

        def _manual_text(self, filename: str) -> str:
            if isinstance(self.manual, Exception):
                raise self.manual
            return self.manual

    return SimpleNamespace(Window=Window, Tab=Tab)


@pytest.fixture
def window(parts):
    win = parts.Window()
    yield win
    win._autosave_timer.stop()
    for index in range(win.tabs.count()):
        win.tabs.widget(index).dirty = False  # closing must not ask
    win.close()


def _warnings(monkeypatch) -> list[tuple[str, str]]:
    from PySide6.QtWidgets import QMessageBox

    seen: list[tuple[str, str]] = []
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda _parent, title, text: seen.append((title, text)),
    )
    return seen


def _answer(monkeypatch, button) -> list[tuple[str, str]]:
    from PySide6.QtWidgets import QMessageBox

    asked: list[tuple[str, str]] = []

    def question(_parent, title, text, _buttons, _default):
        asked.append((title, text))
        return button

    monkeypatch.setattr(QMessageBox, "question", question)
    return asked


def test_localize_asset_copies_a_picked_image_into_figures(tmp_path):
    from epy_export._ui.editor_window import localize_asset

    doc = tmp_path / "doc" / "a.md"
    doc.parent.mkdir()
    logo = tmp_path / "logo.png"
    logo.write_bytes(b"png")
    tab = SimpleNamespace(path=doc)
    assert localize_asset(tab, str(logo)) == "figures/logo.png"
    assert (doc.parent / "figures" / "logo.png").read_bytes() == b"png"
    # A second pick of the same file copies nothing and answers the same.
    assert localize_asset(tab, str(logo)) == "figures/logo.png"


def test_localize_asset_leaves_other_values_alone(tmp_path):
    from epy_export._ui.editor_window import localize_asset

    saved = SimpleNamespace(path=tmp_path / "a.md")
    unsaved = SimpleNamespace(path=None)
    logo = tmp_path / "logo.png"
    logo.write_bytes(b"png")
    assert localize_asset(saved, "figures/x.png") == "figures/x.png"
    assert localize_asset(saved, str(tmp_path / "gone.png")) == str(
        tmp_path / "gone.png"
    )
    assert localize_asset(unsaved, str(logo)) == str(logo)


def test_the_window_exposes_the_static_localizer(parts, tmp_path):
    assert parts.Window._localize_asset(SimpleNamespace(path=None), "x") == "x"


def test_on_active_tab_forwards_to_the_current_tab(window):
    window._on_active_tab("bold", 1, 2)  # no tab: nothing happens
    tab = window._create_tab()
    window.tabs.setCurrentWidget(tab)
    window._on_active_tab("bold", 1, 2)
    assert tab.calls == (1, 2)


def test_format_actions_drive_the_active_tab(window):
    seen: list[tuple[str, tuple[object, ...]]] = []
    window._on_active_tab = lambda name, *args: seen.append((name, args))
    window._build_format_actions()
    assert [a.text() for a in window.heading_actions] == [
        f"Heading {n}" for n in range(1, 7)
    ]
    window.heading_actions[2].trigger()
    window.act_no_heading.trigger()
    window.act_bold.trigger()
    window.act_italic.trigger()
    window.act_inline_code.trigger()
    window.act_link.trigger()
    assert seen == [
        ("set_heading_level", (3,)),
        ("set_heading_level", (0,)),
        ("toggle_bold", ()),
        ("toggle_italic", ()),
        ("toggle_inline_code", ()),
        ("insert_link", ()),
    ]
    assert window.act_link.shortcut().toString() == "Ctrl+K"


def test_add_dropdown_registers_a_popup_button(window):
    from PySide6.QtWidgets import QMenu, QToolBar, QToolButton

    bar = QToolBar()
    menu = QMenu("Menu", window)
    window._add_dropdown(bar, "Insert", menu)
    button, text = window._toolbar_buttons[0]
    assert text == "Insert"
    assert isinstance(button, QToolButton)
    assert button.text() == "Insert"
    assert button.menu() is menu


def test_capture_i18n_snapshots_every_kind_of_holder(window):
    from PySide6.QtGui import QAction, QActionGroup
    from PySide6.QtWidgets import QMenu

    window.act_one = QAction("One", window)
    window.act_blank = QAction("", window)
    window.menu_one = QMenu("Menu", window)
    window.menu_blank = QMenu("", window)
    group = QActionGroup(window)
    grouped = group.addAction("Grouped")
    group.addAction("")
    window.group = group
    listed = QAction("Listed", window)
    window.listed = [listed, QAction("", window), "not an action"]
    mapped = QAction("Mapped", window)
    window.mapped = {"k": mapped, "blank": QAction("", window), "o": 1}
    window._capture_i18n()
    assert window._tr_actions[window.act_one] == "One"
    assert window.act_blank not in window._tr_actions
    assert window._tr_menus == {window.menu_one: "Menu"}
    assert window._tr_actions[grouped] == "Grouped"
    assert window._tr_actions[listed] == "Listed"
    assert window._tr_actions[mapped] == "Mapped"
    assert len(window._tr_actions) == 5  # the three above, grouped, autosave


def test_templates_menu_lists_applies_and_deletes(window, monkeypatch):
    import epy_export._ui.editor_window as module

    names: list[str] = []
    monkeypatch.setattr(module, "list_templates", lambda app: list(names))
    window._build_templates_menu()
    window.act_save_template.trigger()
    assert window.templates_saved == 1

    window.apply_template_menu.aboutToShow.emit()
    (empty,) = window.apply_template_menu.actions()
    assert empty.text() == "(no templates saved)"
    assert not empty.isEnabled()

    names.extend(["alpha", "beta"])
    window.apply_template_menu.aboutToShow.emit()
    window.apply_template_menu.actions()[1].trigger()
    assert window.applied == ["beta"]

    deleted: list[tuple[str, str]] = []
    monkeypatch.setattr(
        module,
        "delete_template",
        lambda app, name: deleted.append((app, name)),
    )
    asked = _answer(monkeypatch, module.QMessageBox.StandardButton.Yes)
    window.delete_template_menu.aboutToShow.emit()
    window.delete_template_menu.actions()[0].trigger()
    assert deleted == [("epy_demo", "alpha")]
    assert asked == [("Delete template", "Delete template 'alpha'?")]
    assert window.statusBar().currentMessage() == "Deleted template: alpha"


def test_delete_template_is_kept_when_the_person_declines(
    window, monkeypatch
):
    import epy_export._ui.editor_window as module

    deleted: list[str] = []
    monkeypatch.setattr(
        module, "delete_template", lambda app, name: deleted.append(name)
    )
    _answer(monkeypatch, module.QMessageBox.StandardButton.No)
    window._delete_template("alpha")
    assert deleted == []


def test_open_document_creates_a_tab_and_loads_the_file(window, tmp_path):
    doc = tmp_path / "a.md"
    doc.write_text("# A", encoding="utf-8")
    tab = window._open_document(doc)
    assert tab is not None
    assert tab.path == doc.resolve()
    assert window.tabs.tabText(window.tabs.indexOf(tab)) == "a.md"


def test_open_document_reuses_the_empty_untitled_tab(window, tmp_path):
    doc = tmp_path / "a.md"
    doc.write_text("# A", encoding="utf-8")
    blank = window._create_tab()
    window.tabs.setCurrentWidget(blank)
    assert window._open_document(doc) is blank
    assert window.tabs.count() == 1


def test_open_document_focuses_the_tab_already_open(window, tmp_path):
    doc = tmp_path / "a.md"
    doc.write_text("# A", encoding="utf-8")
    first = window._open_document(doc)
    window._create_tab().editor.setPlainText("busy")
    window.tabs.setCurrentIndex(1)
    assert window._open_document(doc) is None
    assert window.tabs.currentWidget() is first


def test_open_document_opens_a_new_tab_when_the_current_one_is_used(
    window, tmp_path
):
    a = tmp_path / "a.md"
    b = tmp_path / "b.md"
    a.write_text("# A", encoding="utf-8")
    b.write_text("# B", encoding="utf-8")
    first = window._open_document(a)
    window.tabs.setCurrentWidget(first)
    second = window._open_document(b)
    assert second is not first
    assert window.tabs.count() == 2


def test_open_document_refuses_a_missing_file(window, tmp_path, monkeypatch):
    warned = _warnings(monkeypatch)
    assert window._open_document(tmp_path / "gone.md") is None
    assert warned[0][0] == "epy_demo"
    assert "Not a file" in warned[0][1]


def test_open_document_reads_a_zepy_package(window, tmp_path, monkeypatch):
    import epy_export._ui.editor_window as module

    doc = tmp_path / "inside.md"
    doc.write_text("# In", encoding="utf-8")
    monkeypatch.setattr(module.zepy, "first_markdown", lambda _p: doc)
    tab = window._open_document(tmp_path / "pack.zepy")
    assert tab is not None
    assert tab.path == doc.resolve()


def test_open_document_reports_a_broken_zepy_package(
    window, tmp_path, monkeypatch
):
    import epy_export._ui.editor_window as module

    def broken(_path):
        raise ValueError("no markdown in the package")

    monkeypatch.setattr(module.zepy, "first_markdown", broken)
    warned = _warnings(monkeypatch)
    assert window._open_document(tmp_path / "pack.zepy") is None
    assert warned == [("epy_demo", "no markdown in the package")]


def test_open_manual_opens_one_tab_and_refreshes_it(window):
    window._open_manual("welcome.md")
    tab = window._manual_tab
    assert tab.initial == [("manual body", None)]
    window.manual = "second"
    window._open_manual("welcome.md")
    assert window.tabs.count() == 1
    assert tab.initial[-1] == ("second", None)
    # An edited manual tab is focused, never overwritten.
    tab._dirty = True
    window.manual = "third"
    window._open_manual("welcome.md")
    assert tab.initial[-1] == ("second", None)


def test_open_manual_says_so_when_it_is_not_bundled(window, monkeypatch):
    window.manual = FileNotFoundError("welcome.md")
    warned = _warnings(monkeypatch)
    window._open_manual("welcome.md")
    assert warned == [
        (
            "Manual unavailable",
            "Could not load the bundled manual 'welcome.md'.",
        )
    ]
    assert window.tabs.count() == 0


def test_refresh_tab_title_labels_the_tab_and_the_window(
    window, parts, tmp_path
):
    doc = tmp_path / "a.md"
    tab = window._create_tab()
    window.tabs.setCurrentWidget(tab)
    tab.path = doc
    window._refresh_tab_title(tab)
    assert window.tabs.tabText(0) == "a.md"
    assert window.tabs.tabToolTip(0) == str(doc)
    assert window.windowTitle() == "epy_demo — a.md"
    window._refresh_tab_title(parts.Tab())  # not in the widget
    other = window._create_tab()  # no path, not the current tab
    window._refresh_tab_title(other)
    assert window.tabs.tabText(1) == "Untitled"
    assert window.tabs.tabToolTip(1) == ""


def test_update_window_title_without_a_tab_or_a_path(window):
    window._update_window_title()
    assert window.windowTitle() == "epy_demo"
    tab = window._create_tab()
    window.tabs.setCurrentWidget(tab)
    window.statusBar().showMessage("stale")
    window._update_window_title()
    assert window.windowTitle() == "epy_demo — Untitled"
    assert window.statusBar().currentMessage() == ""


def test_confirm_close_passes_a_clean_tab(window):
    assert window._confirm_close(window._create_tab()) is True


@pytest.mark.parametrize(
    ("button", "saved", "expected"),
    [("Save", True, True), ("Save", False, False), ("Discard", True, True),
     ("Cancel", True, False)],
)
def test_confirm_close_follows_the_answer(
    window, monkeypatch, button, saved, expected
):
    from PySide6.QtWidgets import QMessageBox

    answer = getattr(QMessageBox.StandardButton, button)
    asked = _answer(monkeypatch, answer)
    window.saved_ok = saved
    tab = window._create_tab()
    tab.dirty = True
    assert window._confirm_close(tab) is expected
    assert asked == [
        (
            "Unsaved changes",
            "'untitled.md' has unsaved changes. Save before closing?",
        )
    ]


def test_confirm_close_names_the_file(window, monkeypatch, tmp_path):
    from PySide6.QtWidgets import QMessageBox

    asked = _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    tab = window._create_tab()
    tab.dirty = True
    tab.path = tmp_path / "paper.md"
    assert window._confirm_close(tab) is False
    assert "'paper.md'" in asked[0][1]


def test_close_tab_at_removes_the_tab_and_reopens_the_welcome(
    window, monkeypatch
):
    from PySide6.QtWidgets import QMessageBox

    tab = window._create_tab()
    window._close_tab_at(5)  # no such tab
    assert window.tabs.count() == 1
    tab.dirty = True
    _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    window._close_tab_at(0)
    assert window.tabs.count() == 1
    tab.dirty = False
    window._close_tab_at(0)
    assert window.tabs.count() == 0
    assert tab.cleaned == 1
    assert window.welcomed == 1


def test_closing_one_of_several_tabs_keeps_the_rest(window):
    first = window._create_tab()
    second = window._create_tab()
    window._close_tab_at(0)
    assert window.tabs.count() == 1
    assert window.tabs.widget(0) is second
    assert first.cleaned == 1
    assert window.welcomed == 0


def test_close_tab_ignores_a_foreign_widget(window):
    from PySide6.QtWidgets import QLabel

    window.tabs.addTab(QLabel("x"), "x")
    window._close_tab_at(0)
    assert window.tabs.count() == 1


def test_close_event_asks_every_tab_then_releases_the_previews(
    window, monkeypatch
):
    from PySide6.QtGui import QCloseEvent
    from PySide6.QtWidgets import QLabel, QMessageBox

    window.tabs.addTab(QLabel("foreign"), "x")
    clean = window._create_tab()
    dirty = window._create_tab()
    dirty.dirty = True
    _answer(monkeypatch, QMessageBox.StandardButton.Cancel)
    event = QCloseEvent()
    window.closeEvent(event)
    assert not event.isAccepted()
    assert clean.cleaned == 0

    dirty.dirty = False
    event = QCloseEvent()
    window.closeEvent(event)
    assert event.isAccepted()
    assert (clean.cleaned, dirty.cleaned) == (1, 1)


def test_drop_event_opens_only_supported_files(window, tmp_path):
    from PySide6.QtCore import QUrl

    urls = [
        QUrl.fromLocalFile(str(tmp_path / "a.md")),
        QUrl.fromLocalFile(str(tmp_path / "b.txt")),
    ]
    event = SimpleNamespace(
        mimeData=lambda: SimpleNamespace(urls=lambda: urls)
    )
    window.dropEvent(event)
    assert window.opened == [tmp_path / "a.md"]


def test_toggle_autosave_persists_and_drives_the_timer(window):
    window._toggle_autosave(True)
    assert window._settings.value("autosave") == "true"
    assert window._autosave_timer.isActive()
    window._toggle_autosave(False)
    assert window._settings.value("autosave") == "false"
    assert not window._autosave_timer.isActive()


def test_autosave_writes_only_when_it_is_safe(window, tmp_path):
    tab = window._create_tab()
    window.tabs.setCurrentWidget(tab)
    tab.dirty = True
    tab.path = tmp_path / "a.md"

    window._autosave_current()  # autosave off
    assert window.statusBar().currentMessage() == ""

    window.act_autosave.setChecked(True)
    window._exports_in_flight = 1
    window._autosave_current()  # an export is running
    assert window.statusBar().currentMessage() == ""

    window._exports_in_flight = 0
    tab.dirty = False
    window._autosave_current()  # nothing to write
    tab.dirty = True
    tab.saved = False
    window._autosave_current()  # the save declined (no path)
    assert window.statusBar().currentMessage() == ""

    tab.saved = True
    window._autosave_current()
    assert window.statusBar().currentMessage() == f"Autosaved: {tab.path}"


def test_autosave_without_a_tab_does_nothing(window):
    window.act_autosave.setChecked(True)
    window._autosave_current()


def test_assistant_apply_inserts_at_the_caret(window):
    assert window._assistant_apply("x") is False
    tab = window._create_tab()
    window.tabs.setCurrentWidget(tab)
    tab.editor.setPlainText("abc")
    assert window._assistant_apply("Z") is True
    assert "Z" in tab.editor.toPlainText()


def test_assistant_context_describes_the_active_document(window, tmp_path):
    assert window._assistant_context() == {
        "title": "",
        "document": "",
        "selection": "",
        "language": "en",
        "guide": "step",
    }
    tab = window._create_tab()
    window.tabs.setCurrentWidget(tab)
    tab.path = tmp_path / "a.md"
    tab.editor.setPlainText("one\ntwo")
    cursor = tab.editor.textCursor()
    cursor.select(cursor.SelectionType.Document)
    tab.editor.setTextCursor(cursor)
    context = window._assistant_context()
    assert context["title"] == "a.md"
    assert context["document"] == "one\ntwo"
    assert context["selection"] == "one\ntwo"
    assert context["notes"] == str(tab.path)
    tab.path = None
    assert window._assistant_context()["notes"] == ""


def test_view_modes_follow_every_tab(window):
    from PySide6.QtCore import QSettings
    from PySide6.QtWidgets import QLabel, QToolBar

    from epy_export._core._identities import ORGANIZATION
    from epy_export._ui.view_modes import PREVIEW_VIEW, SPLIT_VIEW

    name = f"mixin_view_modes_{uuid.uuid4().hex}"
    window._app_name = name
    window._i18n = SimpleNamespace(current_language=lambda: "en")
    bar = QToolBar(window)
    window._build_view_modes(bar)  # no tab yet: nothing to follow
    assert len(bar.actions()) == 3

    tabs = [window._create_tab(), window._create_tab()]
    for tab in tabs:
        tab.view = QLabel(tab)
    window.tabs.setCurrentIndex(1)
    window.view_modes.set_mode(PREVIEW_VIEW)
    window.tabs.setCurrentIndex(0)

    assert all(tab.editor.isReadOnly() for tab in tabs)
    assert window._assistant_apply("x") is False
    window.view_modes.set_mode(SPLIT_VIEW)
    assert window._assistant_apply("x") is True
    QSettings(ORGANIZATION, name).clear()
