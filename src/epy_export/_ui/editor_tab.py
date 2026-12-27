"""The editor-tab behaviour the Markdown editor applications share.

One tab is a Markdown buffer next to a web preview. ``epy_reports``,
``epy_slides`` and ``epy_papers`` each carried the same cursor helpers, the
same dirty-flag bookkeeping and the same preview-directory handling.
:class:`EditorTabMixin` is the single copy; a tab class lists it BEFORE
``QWidget`` and keeps only what is its own (what the preview shows, which
dialogs it opens).
"""

from __future__ import annotations

import logging
import shutil
import tempfile
import time
import weakref
from collections.abc import Callable
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from PySide6.QtCore import QEventLoop, QTimer, QUrl
from PySide6.QtGui import QDesktopServices, QTextCursor
from PySide6.QtWebEngineCore import QWebEnginePage
from PySide6.QtWebEngineWidgets import QWebEngineView
from PySide6.QtWidgets import QInputDialog

from epy_export._core._loaders import read_setting
from epy_export._core._markdown_writers._snippets import callout_template

if TYPE_CHECKING:
    from PySide6.QtWidgets import QWidget

    _Base = QWidget
else:
    _Base = object

#: The longest wait, in milliseconds, for each report of the web view while
#: its preview directory is removed; it bounds a view that never reports.
#: Declared, with the reason for its value, in ``preview_release.epyson``.
RELEASE_TIMEOUT_MS = int(read_setting("preview_release")["release_timeout_ms"])

#: The engine closes the preview file a little after it has reported the
#: blank page, and reports nothing when it does: the removal is retried this
#: often, for at most this long.
RELEASE_GRACE_MS = int(read_setting("preview_release")["release_grace_ms"])
RELEASE_POLL_MS = int(read_setting("preview_release")["release_poll_ms"])

_LOG = logging.getLogger(__name__)


class ExternalOpenPage(QWebEnginePage):
    """Throwaway page that redirects any load to the system browser.

    ``QWebEngineView`` swallows ``target="_blank"`` links unless
    ``createWindow`` returns a page; this stand-in receives the popup
    navigation and hands the URL to the OS instead, so "open in new
    window" links actually work from the preview.
    """

    def acceptNavigationRequest(  # noqa: N802 (Qt override)
        self,
        url: QUrl | str,
        _type: QWebEnginePage.NavigationType,
        _is_main_frame: bool,
    ) -> bool:
        # Qt declares this virtual with a url that may arrive as a
        # string; narrowing the parameter to QUrl would have refused
        # exactly the calls the base class promises to make.
        QDesktopServices.openUrl(QUrl(url) if isinstance(url, str) else url)
        self.deleteLater()
        return False


class PreviewView(QWebEngineView):
    """Preview view: popup links go to the system browser."""

    # OPEN, and deliberately not silenced away: Qt declares this
    # virtual on the VIEW as returning a QWebEngineView, and this
    # returns a page. The documented hook for target="_blank" is
    # the PAGE's createWindow; moving it there is a behaviour
    # change in the preview, which is why it is recorded rather
    # than done in a typing pass. Popup handling has no live test.
    def createWindow(  # noqa: N802 (Qt override)  # pyright: ignore[reportIncompatibleMethodOverride] - see the note above
        self, _window_type: QWebEnginePage.WebWindowType
    ) -> QWebEnginePage:
        return ExternalOpenPage(self)


def error_page(label: str, error: Exception) -> str:
    """Return a small HTML page that shows ``error`` under ``label``."""
    msg = str(error).replace("&", "&amp;").replace("<", "&lt;")
    return (
        "<!doctype html><html><head><meta charset='utf-8'></head>"
        "<body style='font-family:monospace;padding:1em;color:#c00'>"
        f"<b>{label}</b><pre>{msg}</pre>"
        "</body></html>"
    )


def _delete_tree(folder: Path) -> bool:
    """Delete ``folder``; return whether it is gone (``False`` while held)."""
    try:
        shutil.rmtree(folder)
    except FileNotFoundError:
        return True
    except OSError:
        return False
    return True


def _delete_released(folder: Path, wait: Callable[[int], None]) -> bool:
    """Delete ``folder`` as soon as its files are released.

    ``wait`` passes ``RELEASE_POLL_MS`` between attempts; after
    ``RELEASE_GRACE_MS`` the answer is ``False``.
    """
    deadline = time.monotonic() + RELEASE_GRACE_MS / 1000
    while not _delete_tree(folder):
        if time.monotonic() >= deadline:
            return False
        wait(RELEASE_POLL_MS)
    return True


def _sleep_ms(ms: int) -> None:
    time.sleep(ms / 1000)


def _run_loop_ms(ms: int) -> None:
    """Process events for ``ms`` milliseconds.

    The loop is quit by a timer of its own, started here. The static
    ``QTimer.singleShot`` is not used: replaced by one that calls at once
    (as widget tests do), it quits the loop before ``exec``, the quit is
    lost and ``exec`` never returns.
    """
    loop = QEventLoop()
    timer = QTimer()
    timer.setSingleShot(True)
    timer.timeout.connect(loop.quit)
    timer.start(ms)
    loop.exec()


def _sweep(folder: Path, finalizer: weakref.finalize) -> None:
    """Remove a preview directory; disarm its finalizer once it is gone.

    Called from a ``destroyed`` signal, where no event loop may run: the
    wait for the engine to release the file is a plain sleep. A file still
    held after the grace is left for the next attempt or for the finalizer.
    """
    if _delete_released(folder, _sleep_ms):
        finalizer.detach()


class EditorTabMixin(_Base):
    """Cursor helpers, dirty flag and preview handling of an editor tab."""

    #: Prefix of the temporary directory the preview page is written to.
    _preview_prefix: ClassVar[str]

    if TYPE_CHECKING:
        editor: Any
        view: Any
        dirtyChanged: Any  # noqa: N815 (Qt signal name)
        pathChanged: Any  # noqa: N815 (Qt signal name)
        _path: Path | None
        _dirty: bool
        _suppress_change: bool
        _expect_render_load: bool
        _render_seq: int
        _last_pos: str
        _preview_tmp_dir: Path | None
        _preview_tmp_finalizer: weakref.finalize | None

        def _render_now(self, *, preserve: bool = False) -> None: ...

    # ------------------------------------------------------------------
    # buffer and file
    # ------------------------------------------------------------------
    def set_initial_text(self, text: str, path: Path | None = None) -> None:
        """Populate the buffer from disk or a template, then render.

        Args:
            text: Initial buffer contents.
            path: Optional path that ``text`` was loaded from.
        """
        self._suppress_change = True
        self.editor.setPlainText(text)
        self._suppress_change = False
        self._path = path
        self._set_dirty(False)
        self._render_now()
        self.pathChanged.emit()

    def save_as(self, path: Path) -> None:
        """Save the buffer to ``path`` and adopt it as the current path."""
        path.write_text(self.editor.toPlainText(), encoding="utf-8")
        self._path = path
        self._set_dirty(False)
        self.pathChanged.emit()
        # Re-render so the preview's <base> uses the new directory.
        self._render_now()

    def _set_dirty(self, value: bool) -> None:
        """Update the dirty flag and notify listeners on change."""
        if self._dirty != value:
            self._dirty = value
            self.dirtyChanged.emit(value)

    # ------------------------------------------------------------------
    # cursor helpers
    # ------------------------------------------------------------------
    def _wrap_selection(
        self, left: str, right: str, placeholder: str = ""
    ) -> None:
        """Wrap the selection in ``left``/``right`` or insert markers.

        Without a selection, ``placeholder`` is inserted between the
        markers and pre-selected so the user can type over it.
        """
        cursor = self.editor.textCursor()
        if cursor.hasSelection():
            text = cursor.selectedText()
            cursor.insertText(f"{left}{text}{right}")
        else:
            cursor.insertText(f"{left}{placeholder}{right}")
            end = cursor.position()
            cursor.setPosition(end - len(right) - len(placeholder))
            cursor.setPosition(
                end - len(right), QTextCursor.MoveMode.KeepAnchor
            )
            self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    def _insert_template(self, template: str, select_token: str) -> None:
        """Insert ``template`` at the caret and select ``select_token``.

        Block-level templates get a leading newline when the caret is
        not already at the start of a line, so the inserted Markdown
        does not glue to the previous paragraph.
        """
        cursor = self.editor.textCursor()
        if "\n" in template and cursor.positionInBlock() != 0:
            cursor.insertText("\n")
        start = cursor.position()
        cursor.insertText(template)
        index = template.find(select_token)
        if index >= 0:
            cursor.setPosition(start + index)
            cursor.setPosition(
                start + index + len(select_token),
                QTextCursor.MoveMode.KeepAnchor,
            )
            self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    def set_heading_level(self, level: int) -> None:
        """Replace the current line's heading prefix with ``level``.

        Args:
            level: ``1``-``6`` to apply that ``#``-level prefix; ``0``
                to strip any existing prefix (turn the line back into
                a paragraph).
        """
        cursor = self.editor.textCursor()
        cursor.movePosition(QTextCursor.MoveOperation.StartOfBlock)
        cursor.movePosition(
            QTextCursor.MoveOperation.EndOfBlock,
            QTextCursor.MoveMode.KeepAnchor,
        )
        stripped = cursor.selectedText().lstrip("#").lstrip(" ")
        if level <= 0:
            new_line = stripped
        else:
            prefix = "#" * max(1, min(level, 6))
            new_line = f"{prefix} {stripped}" if stripped else f"{prefix} "
        cursor.insertText(new_line)
        cursor.movePosition(QTextCursor.MoveOperation.EndOfBlock)
        self.editor.setTextCursor(cursor)
        self.editor.setFocus()

    def insert_callout(self, kind: str = "note") -> None:
        """Insert a Quarto fenced callout, prompting for a title if needed."""
        template = callout_template(kind)
        if "TITLE" in template:
            title, ok = QInputDialog.getText(
                self, "Callout title", "Title:", text=kind.title()
            )
            if ok and title:
                template = template.replace("TITLE", title)
        token = "TITLE" if "TITLE" in template else "BODY"
        self._insert_template(template, token)

    # ------------------------------------------------------------------
    # preview
    # ------------------------------------------------------------------
    def _show_preview_html(self, page: str, *, preserve: bool) -> None:
        """Write ``page`` to a temp file and load it in the preview view.

        A temp ``file://`` URL removes the 2 MB cap ``setHtml`` has. The
        ``?r=`` query forces a real reload and, when ``preserve`` is set,
        the ``#fragment`` carries the position to return to. Never wait on
        a callback.
        """
        if self._preview_tmp_dir is None:
            self._preview_tmp_dir = Path(
                tempfile.mkdtemp(prefix=self._preview_prefix)
            )
            # Removed on explicit cleanup; for a tab closed without cleanup,
            # when the tab and then its view are destroyed (the tab goes
            # first, while its child view may still hold the file, so the
            # view's destruction tries again); otherwise on garbage
            # collection of the tab or at interpreter exit.
            folder = self._preview_tmp_dir
            finalizer = weakref.finalize(
                self, shutil.rmtree, folder, ignore_errors=True
            )
            self._preview_tmp_finalizer = finalizer
            self.destroyed.connect(lambda *_args: _sweep(folder, finalizer))
            self.view.destroyed.connect(
                lambda *_args: _sweep(folder, finalizer)
            )
        preview_path = self._preview_tmp_dir / "preview.html"
        preview_path.write_text(page, encoding="utf-8")
        url = QUrl.fromLocalFile(str(preview_path.resolve()))
        self._render_seq += 1
        url.setQuery(f"r={self._render_seq}")
        if preserve and self._last_pos:
            url.setFragment(self._last_pos)
        self._expect_render_load = True
        self.view.load(url)

    def _on_preview_load_finished(self, _ok: bool) -> None:
        """Drop stale history after render loads (keep it for navigation).

        Every debounced re-render loads a new ``?r=`` URL; without this,
        the session history fills with one entry per keystroke and Back
        walks through them. History that the USER built by navigating
        (an anchor jump, a web link) is preserved: those loads do not
        carry the render flag.
        """
        if self._expect_render_load:
            self._expect_render_load = False
            self.view.history().clear()

    def _remove_preview_dir(self, folder: Path) -> bool:
        """Remove ``folder`` once the web view has let go of its file.

        A loaded page keeps ``preview.html`` open, and on Windows that file
        cannot be deleted while it does. The removal waits for the engine's
        own reports (``loadFinished``), never for a timer: first for a preview
        load still in flight (a load aborted half way can still hold the
        file), then for the blank page the view is sent to. The directory is
        removed once, after the blank page's report. ``RELEASE_TIMEOUT_MS``
        only bounds a view that never reports: when it expires nothing is
        deleted, the view is named in a warning and the directory is left
        for the view's destroyed hook. Returns whether it is gone.
        """
        view = self.view
        loop = QEventLoop()
        guard = QTimer()
        guard.setSingleShot(True)
        guard.timeout.connect(loop.quit)
        expired: list[bool] = []
        guard.timeout.connect(lambda: expired.append(True))
        view.loadFinished.connect(loop.quit)
        try:
            if self._expect_render_load:
                guard.start(RELEASE_TIMEOUT_MS)
                loop.exec()
            view.setUrl(QUrl("about:blank"))
            guard.start(RELEASE_TIMEOUT_MS)
            loop.exec()
        finally:
            guard.stop()
            view.loadFinished.disconnect(loop.quit)
        view.history().clear()
        if expired:
            _LOG.warning(
                "%s: preview view %r never reported a load within %d ms; "
                "%s is left in place for the view's destroyed hook",
                type(self).__name__,
                view.objectName() or type(view).__name__,
                RELEASE_TIMEOUT_MS,
                folder,
            )
            return False
        if _delete_released(folder, _run_loop_ms):
            return True
        _LOG.warning(
            "%s: the preview file is still held %d ms after the blank page "
            "loaded; %s is left in place for the view's destroyed hook",
            type(self).__name__,
            RELEASE_GRACE_MS,
            folder,
        )
        return False

    def cleanup_preview_tmp(self) -> None:
        """Delete the temp directory backing the live preview (call on close).

        When the engine still holds the file after the blank page loaded,
        the directory is removed when the view itself is destroyed, and the
        finalizer stays armed for interpreter exit.
        """
        folder = self._preview_tmp_dir
        if folder is None:
            return
        self._preview_tmp_dir = None
        finalizer = self._preview_tmp_finalizer
        if self._remove_preview_dir(folder):
            if finalizer is not None:
                finalizer.detach()
            self._preview_tmp_finalizer = None
            return
        if finalizer is not None:
            self.view.destroyed.connect(
                lambda *_args: _sweep(folder, finalizer)
            )
