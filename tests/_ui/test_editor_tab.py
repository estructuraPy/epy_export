"""The editor-tab behaviour the editor applications share."""

from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()


@pytest.fixture(scope="module")
def qt_app(qt_session_app):
    """The session's offscreen QApplication."""
    return qt_session_app


def _fake_view(*, reports: bool = True) -> Any:
    """The slice of the web view the mixin drives.

    Like the engine, it reports ``loadFinished`` from the event loop after a
    ``setUrl``, never inside the call; ``reports=False`` is a view that never
    reports at all.
    """
    from PySide6.QtCore import QObject, QTimer, Signal

    class FakeView(QObject):
        loadFinished = Signal(bool)  # noqa: N815 (Qt signal name)

        def __init__(self) -> None:
            super().__init__()
            self.loaded: list[Any] = []
            self.urls: list[str] = []
            self.cleared = 0

        def load(self, url: Any) -> None:
            self.loaded.append(url)
            if reports:
                self._report_later()

        def setUrl(self, url: Any) -> None:  # noqa: N802 (Qt name)
            self.urls.append(url.toString())
            if reports:
                self._report_later()

        def _report_later(self) -> None:
            # A timer of its own, not the static singleShot a test may
            # replace: the report never arrives inside the call.
            timer = QTimer(self)
            timer.setSingleShot(True)
            timer.timeout.connect(lambda: self.loadFinished.emit(True))
            timer.start(0)

        def history(self) -> SimpleNamespace:
            return SimpleNamespace(clear=self._clear)

        def _clear(self) -> None:
            self.cleared += 1

    return FakeView()


@pytest.fixture
def tab(qt_app):
    from PySide6.QtCore import Signal
    from PySide6.QtWidgets import QPlainTextEdit, QWidget

    from epy_export._ui.editor_tab import EditorTabMixin

    class Tab(EditorTabMixin, QWidget):
        _preview_prefix = "epy_export_tab_test_"
        dirtyChanged = Signal(bool)  # noqa: N815 (Qt signal name)
        pathChanged = Signal()  # noqa: N815 (Qt signal name)

        def __init__(self) -> None:
            super().__init__()
            self.editor = QPlainTextEdit()
            self.view = _fake_view()
            self.view.loadFinished.connect(self._on_preview_load_finished)
            self._path: Path | None = None
            self._dirty = True
            self._suppress_change = False
            self._expect_render_load = False
            self._render_seq = 0
            self._last_pos = ""
            self._preview_tmp_dir: Path | None = None
            self.renders = 0
            self.dirty_events: list[bool] = []
            self.path_events = 0
            self.dirtyChanged.connect(self.dirty_events.append)
            self.pathChanged.connect(self._count_path)

        def _count_path(self) -> None:
            self.path_events += 1

        def _render_now(self, *, preserve: bool = False) -> None:
            self.renders += 1

    widget = Tab()
    yield widget
    finalizer = getattr(widget, "_preview_tmp_finalizer", None)
    if finalizer is not None:
        finalizer()


def test_set_initial_text_loads_renders_and_goes_clean(tab, tmp_path):
    path = tmp_path / "a.md"
    tab.set_initial_text("# Hello", path)
    assert tab.editor.toPlainText() == "# Hello"
    assert tab._path == path
    assert tab.dirty_events == [False]
    assert tab.renders == 1
    assert tab.path_events == 1
    assert tab._suppress_change is False


def test_set_initial_text_defaults_to_no_path(tab):
    tab.set_initial_text("x")
    assert tab._path is None


def test_save_as_writes_adopts_the_path_and_renders(tab, tmp_path):
    tab.editor.setPlainText("body")
    target = tmp_path / "out.md"
    tab.save_as(target)
    assert target.read_text(encoding="utf-8") == "body"
    assert tab._path == target
    assert tab.dirty_events == [False]
    assert (tab.path_events, tab.renders) == (1, 1)


def test_set_dirty_notifies_only_on_change(tab):
    tab._set_dirty(True)  # already dirty
    tab._set_dirty(False)
    tab._set_dirty(False)
    assert tab.dirty_events == [False]


def test_wrap_selection_wraps_a_selection(tab):
    tab.editor.setPlainText("word")
    cursor = tab.editor.textCursor()
    cursor.select(cursor.SelectionType.Document)
    tab.editor.setTextCursor(cursor)
    tab._wrap_selection("**", "**", "bold")
    assert tab.editor.toPlainText() == "**word**"


def test_wrap_selection_inserts_and_selects_the_placeholder(tab):
    tab._wrap_selection("*", "*", "text")
    assert tab.editor.toPlainText() == "*text*"
    assert tab.editor.textCursor().selectedText() == "text"


def test_insert_template_selects_the_token(tab):
    tab._insert_template("a [TOKEN] b", "TOKEN")
    assert tab.editor.toPlainText() == "a [TOKEN] b"
    assert tab.editor.textCursor().selectedText() == "TOKEN"


def test_insert_template_without_the_token_selects_nothing(tab):
    tab._insert_template("plain", "MISSING")
    assert not tab.editor.textCursor().hasSelection()


def test_block_template_starts_on_its_own_line(tab):
    tab.editor.setPlainText("para")
    cursor = tab.editor.textCursor()
    cursor.movePosition(cursor.MoveOperation.End)
    tab.editor.setTextCursor(cursor)
    tab._insert_template("::: note\nBODY\n:::", "BODY")
    assert tab.editor.toPlainText().startswith("para ") or (
        tab.editor.toPlainText().startswith("para\n::: note")
    )
    assert tab.editor.textCursor().selectedText() == "BODY"


@pytest.mark.parametrize(
    ("line", "level", "expected"),
    [
        ("text", 2, "## text"),
        ("# text", 3, "### text"),
        ("### text", 0, "text"),
        ("", 4, "#### "),
        ("text", 99, "###### text"),
    ],
)
def test_set_heading_level(tab, line, level, expected):
    tab.editor.setPlainText(line)
    tab.set_heading_level(level)
    assert tab.editor.toPlainText() == expected


def test_insert_callout_without_a_title_prompt(tab, monkeypatch):
    import epy_export._ui.editor_tab as module

    monkeypatch.setattr(module, "callout_template", lambda kind: f"[{kind}]")
    tab.insert_callout("tip")
    assert tab.editor.toPlainText() == "[tip]"


@pytest.mark.parametrize(
    ("answer", "expected"),
    [(("Named", True), "::: Named :::"), (("", True), "::: TITLE :::"),
     (("Named", False), "::: TITLE :::")],
)
def test_insert_callout_prompts_for_the_title(
    tab, monkeypatch, answer, expected
):
    import epy_export._ui.editor_tab as module

    monkeypatch.setattr(
        module, "callout_template", lambda kind: "::: TITLE :::"
    )
    asked: list[str] = []

    def get_text(_parent, _title, _label, text=""):
        asked.append(text)
        return answer

    monkeypatch.setattr(module.QInputDialog, "getText", get_text)
    tab.insert_callout("warning")
    assert asked == ["Warning"]
    assert tab.editor.toPlainText() == expected


def test_show_preview_html_writes_a_temp_page_and_loads_it(tab):
    tab._show_preview_html("<p>a</p>", preserve=False)
    folder = tab._preview_tmp_dir
    assert folder is not None
    assert folder.name.startswith("epy_export_tab_test_")
    assert (folder / "preview.html").read_text(encoding="utf-8") == "<p>a</p>"
    (url,) = tab.view.loaded
    assert url.query() == "r=1"
    assert url.fragment() == ""
    assert tab._expect_render_load is True

    tab._last_pos = "slide-3"
    tab._show_preview_html("<p>b</p>", preserve=True)
    assert tab._preview_tmp_dir == folder
    assert tab.view.loaded[1].query() == "r=2"
    assert tab.view.loaded[1].fragment() == "slide-3"

    tab._show_preview_html("<p>c</p>", preserve=False)
    assert tab.view.loaded[2].fragment() == ""


def test_preview_directory_is_removed_by_its_finalizer(tab):
    tab._show_preview_html("<p>a</p>", preserve=False)
    folder = tab._preview_tmp_dir
    tab._preview_tmp_finalizer()
    assert not folder.exists()


def test_load_finished_drops_only_render_history(tab):
    tab._on_preview_load_finished(True)
    assert tab.view.cleared == 0
    tab._expect_render_load = True
    tab._on_preview_load_finished(True)
    assert tab.view.cleared == 1
    assert tab._expect_render_load is False


def test_remove_preview_dir_removes_a_directory(tab, tmp_path):
    folder = tmp_path / "preview"
    folder.mkdir()
    assert tab._remove_preview_dir(folder) is True
    assert tab.view.urls == ["about:blank"]
    assert tab.view.cleared == 1
    assert tab._remove_preview_dir(folder) is True  # already gone


def test_remove_preview_dir_waits_for_the_blank_page_then_deletes_once(
    tab, tmp_path, monkeypatch
):
    import shutil

    folder = tmp_path / "preview"
    folder.mkdir()
    real = shutil.rmtree
    seen: list[list[str]] = []

    def record(path):
        if path == folder:
            seen.append(list(tab.view.urls))
        real(path)

    monkeypatch.setattr(shutil, "rmtree", record)
    assert tab._remove_preview_dir(folder) is True
    # One removal, and only after the view had been sent to the blank page
    # and had reported it loaded.
    assert seen == [["about:blank"]]


def test_remove_preview_dir_reports_a_file_still_held(
    tab, tmp_path, monkeypatch, caplog
):
    import logging
    import shutil

    import epy_export._ui.editor_tab as module

    attempts: list[object] = []
    real = shutil.rmtree

    def locked(path, ignore_errors=False):
        if path != tmp_path:  # another tab's preview, swept on the way
            real(path, ignore_errors=ignore_errors)
            return
        attempts.append(path)
        raise PermissionError("locked")

    monkeypatch.setattr(shutil, "rmtree", locked)
    monkeypatch.setattr(module, "RELEASE_GRACE_MS", 120)
    monkeypatch.setattr(module, "RELEASE_POLL_MS", 10)
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        assert tab._remove_preview_dir(tmp_path) is False
    assert len(attempts) > 1
    (message,) = [r.getMessage() for r in caplog.records]
    assert "still held 120 ms" in message and str(tmp_path) in message


def test_cleanup_ends_when_single_shot_calls_at_once(tab, monkeypatch, caplog):
    """A held preview and a synchronous ``singleShot`` must not hang.

    A widget test replaces ``QTimer.singleShot`` with a direct call. The
    wait between removal attempts used it to quit its event loop, so the
    quit came before ``exec`` and cleanup never returned.
    """
    import logging
    import shutil

    from PySide6.QtCore import QTimer

    import epy_export._ui.editor_tab as module

    tab._show_preview_html("<p>a</p>", preserve=False)
    folder = tab._preview_tmp_dir
    real = shutil.rmtree
    released: list[bool] = []

    def held(path, ignore_errors=False):
        if path == folder and not released:
            raise PermissionError("still held")
        real(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(shutil, "rmtree", held)
    monkeypatch.setattr(module, "RELEASE_GRACE_MS", 60)
    monkeypatch.setattr(module, "RELEASE_POLL_MS", 10)
    monkeypatch.setattr(
        QTimer, "singleShot", staticmethod(lambda _ms, fn: fn())
    )
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        tab.cleanup_preview_tmp()
    (message,) = [r.getMessage() for r in caplog.records]
    assert "still held 60 ms" in message and str(folder) in message
    assert folder.exists()
    released.append(True)
    tab.view.destroyed.emit()
    assert not folder.exists()


def test_a_preview_still_loading_reports_before_the_blank_page(
    tab, tmp_path, monkeypatch
):
    """The in-flight load is waited for, then the blank page, then a delete."""
    import shutil

    from PySide6.QtCore import QTimer

    folder = tmp_path / "preview"
    folder.mkdir()
    real = shutil.rmtree
    events: list[str] = []
    tab.view.loadFinished.connect(lambda _ok: events.append("report"))
    real_set_url = tab.view.setUrl

    def set_url(url):
        events.append("blank")
        real_set_url(url)

    def record(path):
        events.append("delete")
        real(path)

    tab._expect_render_load = True
    QTimer.singleShot(0, lambda: tab.view.loadFinished.emit(True))
    monkeypatch.setattr(tab.view, "setUrl", set_url)
    monkeypatch.setattr(shutil, "rmtree", record)
    assert tab._remove_preview_dir(folder) is True
    assert events == ["report", "blank", "report", "delete"]
    assert tab._expect_render_load is False


def test_a_view_that_never_reports_is_bounded_and_named(
    tab, tmp_path, monkeypatch, caplog
):
    """The bound expires: nothing is deleted, the view and folder are named."""
    import logging

    import epy_export._ui.editor_tab as module

    tab.view = _fake_view(reports=False)
    tab.view.setObjectName("previewView")
    tab._expect_render_load = True
    monkeypatch.setattr(module, "RELEASE_TIMEOUT_MS", 20)
    folder = tmp_path / "preview"
    folder.mkdir()
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        assert tab._remove_preview_dir(folder) is False
    assert folder.is_dir()
    (message,) = [r.getMessage() for r in caplog.records]
    assert "'previewView'" in message
    assert str(folder) in message
    assert "20 ms" in message


def test_an_unnamed_view_is_named_by_its_class(
    tab, tmp_path, monkeypatch, caplog
):
    import logging

    import epy_export._ui.editor_tab as module

    tab.view = _fake_view(reports=False)
    monkeypatch.setattr(module, "RELEASE_TIMEOUT_MS", 20)
    with caplog.at_level(logging.WARNING, logger=module.__name__):
        assert tab._remove_preview_dir(tmp_path) is False
    assert "'FakeView'" in caplog.records[0].getMessage()


def test_the_bound_is_declared_in_config():
    import epy_export._ui.editor_tab as module
    from epy_export._core._loaders import read_setting

    setting = read_setting("preview_release")
    assert setting["release_timeout_ms"] == module.RELEASE_TIMEOUT_MS
    assert setting["audit_notes"]


def test_cleanup_removes_the_preview_and_disarms_the_finalizer(tab):
    tab._show_preview_html("<p>a</p>", preserve=False)
    folder = tab._preview_tmp_dir
    finalizer = tab._preview_tmp_finalizer
    tab.cleanup_preview_tmp()
    assert not folder.exists()
    assert tab._preview_tmp_dir is None
    assert tab._preview_tmp_finalizer is None
    assert not finalizer.alive
    tab.cleanup_preview_tmp()  # nothing left to remove


def test_a_held_preview_is_removed_when_the_view_is_destroyed(
    tab, monkeypatch
):
    import shutil

    import epy_export._ui.editor_tab as module

    tab._show_preview_html("<p>a</p>", preserve=False)
    folder = tab._preview_tmp_dir
    real = shutil.rmtree

    released: list[bool] = []

    def held(path, ignore_errors=False):
        if not released:
            raise PermissionError("still held")
        real(path, ignore_errors=ignore_errors)

    monkeypatch.setattr(shutil, "rmtree", held)
    monkeypatch.setattr(module, "RELEASE_GRACE_MS", 0)
    tab.cleanup_preview_tmp()
    assert folder.exists()  # the engine still held it
    assert tab._preview_tmp_finalizer.alive  # armed for interpreter exit
    released.append(True)
    tab.view.destroyed.emit()
    assert not folder.exists()


def test_a_sweep_keeps_the_finalizer_while_the_folder_is_held(
    tmp_path, monkeypatch
):
    import shutil
    import weakref

    import epy_export._ui.editor_tab as module
    from epy_export._ui.editor_tab import _sweep

    folder = tmp_path / "preview"
    folder.mkdir()
    owner = type("Owner", (), {})()
    finalizer = weakref.finalize(owner, lambda: None)

    def held(_path):
        raise PermissionError("still held")

    monkeypatch.setattr(shutil, "rmtree", held)
    monkeypatch.setattr(module, "RELEASE_GRACE_MS", 30)
    monkeypatch.setattr(module, "RELEASE_POLL_MS", 10)
    _sweep(folder, finalizer)
    assert folder.exists()
    assert finalizer.alive
    finalizer.detach()


@pytest.mark.parametrize("path", ["cleanup", "destroyed"])
def test_a_file_released_after_the_blank_page_is_still_removed(
    tab, monkeypatch, path
):
    """The engine lets go a moment late: the removal is retried."""
    import shutil

    import epy_export._ui.editor_tab as module

    tab._show_preview_html("<p>a</p>", preserve=False)
    folder = tab._preview_tmp_dir
    real = shutil.rmtree
    refusals: list[str] = []

    def released_on_the_fourth_attempt(target, ignore_errors=False):
        if len(refusals) < 3:
            refusals.append(str(target))
            raise PermissionError("still held")
        real(target, ignore_errors=ignore_errors)

    monkeypatch.setattr(shutil, "rmtree", released_on_the_fourth_attempt)
    monkeypatch.setattr(module, "RELEASE_POLL_MS", 5)
    if path == "cleanup":
        tab.cleanup_preview_tmp()
        assert tab._preview_tmp_finalizer is None
    else:
        tab.view.destroyed.emit()
    assert not folder.exists()
    assert len(refusals) == 3


@pytest.mark.parametrize("removed", [True, False])
def test_cleanup_of_a_preview_set_without_a_finalizer(
    tab, tmp_path, monkeypatch, removed
):
    """A subclass may set the directory itself: nothing is left to disarm."""
    monkeypatch.setattr(tab, "_remove_preview_dir", lambda _folder: removed)
    tab._preview_tmp_dir = tmp_path
    tab._preview_tmp_finalizer = None
    tab.cleanup_preview_tmp()
    assert tab._preview_tmp_dir is None
    assert tab._preview_tmp_finalizer is None


def test_a_real_web_view_lets_go_of_its_preview_under_load(tab):
    """Several real engines, each closed right after its preview loaded.

    No sleep: each step waits on the engine's own ``loadFinished``.
    """
    from PySide6.QtCore import QEventLoop
    from PySide6.QtWebEngineWidgets import QWebEngineView

    folders = []
    for index in range(4):
        view = QWebEngineView()
        view.loadFinished.connect(tab._on_preview_load_finished)
        tab.view = view
        loop = QEventLoop()
        view.loadFinished.connect(loop.quit)
        tab._show_preview_html(f"<p>{index}</p>" * 2000, preserve=False)
        loop.exec()
        folders.append(tab._preview_tmp_dir)
        tab.cleanup_preview_tmp()
        view.deleteLater()
    _destroy_deferred()
    assert [folder.exists() for folder in folders] == [False] * 4


def _destroy_deferred() -> None:
    """Destroy the views queued by ``deleteLater``.

    A folder the engine still held after the blank page is removed by the
    view's destroyed hook.
    """
    from PySide6.QtCore import QCoreApplication, QEvent

    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    QCoreApplication.processEvents()


def test_a_real_web_view_lets_go_of_a_preview_still_loading(tab):
    """A preview closed while still loading is removed all the same.

    The cleanup waits for the in-flight load's report before the blank page.
    """
    from PySide6.QtWebEngineWidgets import QWebEngineView

    folders = []
    for index in range(4):
        view = QWebEngineView()
        view.loadFinished.connect(tab._on_preview_load_finished)
        tab.view = view
        tab._show_preview_html(f"<p>{index}</p>" * 2000, preserve=False)
        folders.append(tab._preview_tmp_dir)
        tab.cleanup_preview_tmp()
        view.deleteLater()
    _destroy_deferred()
    assert [folder.exists() for folder in folders] == [False] * 4


def test_error_page_escapes_the_message():
    from epy_export._ui.editor_tab import error_page

    page = error_page("Render error", ValueError("a < b & c"))
    assert "<b>Render error</b>" in page
    assert "a &lt; b &amp; c" in page


def test_external_links_go_to_the_system_browser(qt_app, monkeypatch):
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices

    import epy_export._ui.editor_tab as module

    opened: list[str] = []
    monkeypatch.setattr(
        QDesktopServices, "openUrl", lambda url: opened.append(url.toString())
    )
    page = module.ExternalOpenPage(None)
    kind = module.QWebEnginePage.NavigationType.NavigationTypeLinkClicked
    accepted = page.acceptNavigationRequest("https://a.example/", kind, True)
    assert accepted is False
    assert (
        page.acceptNavigationRequest(QUrl("https://b.example/"), kind, True)
        is False
    )
    assert opened == ["https://a.example/", "https://b.example/"]


def test_the_preview_view_hands_popups_to_the_external_page(qt_app):
    import epy_export._ui.editor_tab as module

    view = module.PreviewView()
    page = view.createWindow(module.QWebEnginePage.WebWindowType.WebBrowserTab)
    assert isinstance(page, module.ExternalOpenPage)
