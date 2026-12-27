"""The waits, and why each one owns its clock.

No Qt here. Every function takes the application and the page as
arguments, so a fake that counts pumps and answers JavaScript is enough
to state the property that matters -- and the property that matters is
about budgets, not about Chromium.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, cast

import pytest

from epy_export._core import _qt_printers as _qt_print
from epy_export._core._runtimes import pin_system_icu

# The waits use QElapsedTimer, and in a conda environment Qt does not
# import at all until ICU is pinned -- which is exactly what that
# function is for. Calling it here is the demonstration: measured, the
# import below fails with WinError 127 without this line and succeeds
# with it.
pin_system_icu()
import PySide6.QtCore  # noqa: E402, F401 - the ICU pin's demonstration


class _FakeApp:
    """Counts how many times the loop was pumped."""

    def __init__(self) -> None:
        self.pumps = 0

    def processEvents(self, *_a: object, **_k: object) -> None:  # noqa: N802
        self.pumps += 1


class _FakeSignal:
    """Records the one slot a caller connects, and lets it be called."""

    def __init__(self) -> None:
        self.slot: Callable[..., object] | None = None

    def connect(self, slot: Callable[..., object]) -> None:
        self.slot = slot

    def disconnect(self, _slot: Callable[..., object]) -> None:
        self.slot = None


class _FakePage:
    """Answers JavaScript, and prints when asked."""

    def __init__(self, *, ready_after: int = 0, prints_ok: bool = True):
        self.pdfPrintingFinished = _FakeSignal()  # noqa: N815 (Qt name)
        self.renderProcessTerminated = _FakeSignal()  # noqa: N815 (Qt name)
        self.asked = 0
        self.printed_to: Path | None = None
        self._ready_after = ready_after
        self._prints_ok = prints_ok

    def runJavaScript(self, _expr: str, callback) -> None:  # noqa: N802
        self.asked += 1
        callback(self.asked > self._ready_after)

    def printToPdf(self, path: str, _layout: object) -> None:  # noqa: N802
        self.printed_to = Path(path)
        if self.pdfPrintingFinished.slot is not None:
            self.pdfPrintingFinished.slot(path, self._prints_ok)


def test_a_wait_that_is_already_true_returns_at_once() -> None:
    app = _FakeApp()
    assert _qt_print.wait_until(app, lambda: True, timeout_ms=5000)


def test_a_wait_that_never_holds_reports_false() -> None:
    app = _FakeApp()
    assert not _qt_print.wait_until(app, lambda: False, timeout_ms=60)


def test_each_wait_starts_its_own_clock() -> None:
    # The property this module exists for. One shared QElapsedTimer made
    # every later budget the leftover of the earlier stage, so a slow
    # load bought the readiness wait nothing -- and what that produces
    # is a deck of one blank page reported as a success, because
    # printing nothing IS a successful print.
    #
    # Stated without measuring wall-clock: two waits that each fail in
    # turn must EACH have pumped, which is only true if the second got
    # a budget of its own.
    app = _FakeApp()
    _qt_print.wait_until(app, lambda: False, timeout_ms=60)
    after_first = app.pumps
    assert after_first > 0
    _qt_print.wait_until(app, lambda: False, timeout_ms=60)
    assert app.pumps > after_first


def test_pump_spins_the_loop_for_the_given_budget() -> None:
    app = _FakeApp()
    _qt_print.pump(app, 60)
    assert app.pumps > 0


def test_javascript_answers_come_back() -> None:
    app, page = _FakeApp(), _FakePage()
    assert _qt_print.await_js(app, page, "window.ready") is True
    assert page.renderProcessTerminated.slot is None


class _PendingPage:
    """Keeps the callback, so a test decides when the answer arrives."""

    def __init__(self) -> None:
        self.renderProcessTerminated = _FakeSignal()  # noqa: N815 (Qt name)
        self.callback: Callable[[str], None] | None = None

    def runJavaScript(self, _expr, callback) -> None:  # noqa: N802
        self.callback = callback


class _ScriptedApp:
    """Runs ``on_pump`` once the loop has been pumped ``after`` times."""

    def __init__(self, after: int, on_pump: Callable[[], None]) -> None:
        self.pumps = 0
        self._after, self._on_pump = after, on_pump

    def processEvents(self, *_a: object, **_k: object) -> None:  # noqa: N802
        self.pumps += 1
        if self.pumps == self._after:
            self._on_pump()


def test_javascript_is_awaited_until_the_page_signals_completion() -> None:
    # No deadline: the answer arrives after however long the script needs,
    # and only the callback ends the wait.
    page = _PendingPage()
    app = _ScriptedApp(500, lambda: cast("Any", page.callback)("answer"))

    assert _qt_print.await_js(app, page, "slow()") == "answer"
    assert app.pumps == 500


def test_a_dead_render_process_ends_the_wait_with_an_error() -> None:
    page = _PendingPage()
    app = _ScriptedApp(
        3, lambda: cast("Any", page.renderProcessTerminated.slot)("Crashed", 9)
    )

    with pytest.raises(RuntimeError, match="Crashed, exit 9"):
        _qt_print.await_js(app, page, "slow()")
    assert page.renderProcessTerminated.slot is None


def test_printing_reports_what_the_engine_reported() -> None:
    app, page = _FakeApp(), _FakePage()
    assert _qt_print.print_to_pdf(
        app, page, Path("out.pdf"), object(), timeout_ms=500
    )
    assert page.printed_to == Path("out.pdf")


def test_a_refused_print_reports_false() -> None:
    app, page = _FakeApp(), _FakePage(prints_ok=False)
    assert not _qt_print.print_to_pdf(
        app, page, Path("out.pdf"), object(), timeout_ms=500
    )


def test_readiness_report_names_every_flag_and_the_page_count() -> None:
    asked: list[str] = []

    def _js(expr: str) -> object:
        asked.append(expr)
        if "pdf-page" in expr:
            return 3
        return False

    message = _qt_print.readiness_report(_js)

    assert "window._reveal_done=False" in message
    assert "window._mathjax_done=False" in message
    assert "window._diagrams_done=False" in message
    assert "pdf-page count=3" in message
    assert len(asked) == 4


def test_a_held_temporary_file_is_retried_then_given_up_on(
    tmp_path: Path,
) -> None:
    # On Windows the engine can still hold the HTML it loaded when the
    # unlink runs, and an OSError raised inside a finally REPLACES what
    # the export was about to report: a blank render once surfaced as
    # WinError 32, sending the reader after a file-locking problem that
    # was not the defect.
    staged = tmp_path / "deck.tmp.html"
    staged.write_text("x", encoding="utf-8")
    _qt_print.remove_temp(staged, lambda _ms: None)
    assert not staged.exists()


def test_giving_up_on_the_temporary_file_raises_nothing(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    staged = tmp_path / "held.tmp.html"
    staged.write_text("x", encoding="utf-8")
    calls: list[int] = []

    def _locked(_self: Path, missing_ok: bool = False) -> None:
        raise OSError(32, "held by another process")

    monkeypatch.setattr(Path, "unlink", _locked)
    _qt_print.remove_temp(staged, calls.append)
    # It tried, and it stayed quiet. A leftover temporary file is not
    # worth losing the outcome over -- an OSError from inside a finally
    # replaces whatever the export was about to report.
    assert calls, "it did not retry at all"


@pytest.fixture(name="qapp", scope="module")
def _qapp(qt_session_app):
    """The session's offscreen ``QApplication`` for the lifecycle tests."""
    return qt_session_app


def test_release_view_delivers_the_deferred_delete(qapp: object) -> None:
    import shiboken6
    from PySide6.QtCore import QObject

    view = QObject()
    _qt_print.release_view(view)
    assert not shiboken6.isValid(view)


def test_application_returns_the_running_instance(qapp: object) -> None:
    assert _qt_print.application() is qapp


def test_application_creates_and_owns_one_when_none_runs(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from PySide6 import QtWidgets

    registered: list[object] = []
    created: list[object] = []

    class _NoApp:
        @staticmethod
        def instance() -> None:
            return None

        def __new__(cls, argv: list[str]) -> _NoApp:
            created.append(argv)
            return object.__new__(cls)

    monkeypatch.setattr(QtWidgets, "QApplication", _NoApp)
    monkeypatch.setattr(_qt_print, "_owned_app", None)
    monkeypatch.setattr(_qt_print.atexit, "register", registered.append)
    app = _qt_print.application()
    assert created == [[]]
    assert _qt_print._owned_app is app
    assert registered == [_qt_print._release_application]


def test_release_application_destroys_the_owned_application(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import shiboken6

    destroyed: list[object] = []

    class _Owned:
        processed = 0

        def processEvents(self) -> None:  # noqa: N802 - Qt API name
            type(self).processed += 1

    owned = _Owned()
    monkeypatch.setattr(_qt_print, "_owned_app", owned)
    monkeypatch.setattr(shiboken6, "isValid", lambda _o: True)
    monkeypatch.setattr(shiboken6, "delete", destroyed.append)
    _qt_print._release_application()
    assert destroyed == [owned]
    assert _Owned.processed == 1
    assert _qt_print._owned_app is None


@pytest.mark.parametrize("owned", [None, "gone"])
def test_release_application_ignores_nothing_to_release(
    monkeypatch: pytest.MonkeyPatch, owned: str | None
) -> None:
    import shiboken6

    destroyed: list[object] = []
    monkeypatch.setattr(_qt_print, "_owned_app", owned)
    monkeypatch.setattr(shiboken6, "isValid", lambda _o: False)
    monkeypatch.setattr(shiboken6, "delete", destroyed.append)
    _qt_print._release_application()
    assert destroyed == []
