"""Shared pytest configuration."""

from __future__ import annotations

import functools
import os
from collections.abc import Iterator
from typing import TYPE_CHECKING

import pytest

if TYPE_CHECKING:
    from PySide6.QtWidgets import QApplication


@pytest.fixture(autouse=True, scope="session")
def _never_open_a_browser():
    """No test may open a browser tab, whatever it passes for display.

    Plotly's ``fig.show()`` outside a notebook does not draw anything locally:
    it starts an ephemeral HTTP server on 127.0.0.1, points the default
    browser at it, and blocks until that one request arrives. A test run that
    opens tabs is a test run nobody can leave unattended.

    Installed in EVERY repo rather than only where a scan found display calls.
    Going by scan is what let the tabs come back twice: a regex missed six
    repos because it could not cross a line end, and the AST scan that
    replaced it still only sees a display keyword passed as a literal ``True``
    -- one passed positionally, through a variable or from a parametrize list
    is invisible to both. The fixture is inert where nothing displays, so
    predicting which repos need it buys nothing and costs a recurrence.

    The branch under test still executes and still counts as covered; it just
    cannot reach a browser. This is the half the housekeeper's Rule 14 audits
    cannot see -- they read library ``src/``, and this lives in ``tests/``.
    """
    try:
        import plotly.graph_objects as go
    except ImportError:
        yield
        return

    original = go.Figure.show
    go.Figure.show = lambda self, *args, **kwargs: None
    try:
        yield
    finally:
        go.Figure.show = original


@pytest.fixture(scope="session")
def qt_session_app() -> Iterator[QApplication]:
    """The one offscreen ``QApplication`` of the whole test run.

    Every Qt test module used to build its own with ``QApplication.instance()
    or QApplication([])`` in a module-scoped fixture. The module that created
    the application held the only reference, so the application was
    destroyed when that module ended -- with widgets, pixmaps and styles of
    its tests still alive -- and the next module created another one. A
    process that creates and destroys ``QApplication`` repeatedly corrupts
    Qt's global state, and that surfaced as a segmentation fault (exit 139)
    at interpreter teardown, AFTER every result had been printed.

    One application owns the whole run. At the end every top-level widget a
    test left open is closed, the deferred deletes are delivered while the
    interpreter is still healthy, and only then is the application deleted.
    """
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    import shiboken6
    from PySide6.QtCore import QCoreApplication, QEvent
    from PySide6.QtWidgets import QApplication

    existing = QApplication.instance()
    app = existing if isinstance(existing, QApplication) else QApplication([])
    yield app
    for widget in QApplication.topLevelWidgets():
        widget.close()
        widget.deleteLater()
    app.processEvents()
    QCoreApplication.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    app.processEvents()
    if existing is None and shiboken6.isValid(app):
        shiboken6.delete(app)


@functools.cache
def _arial_narrow_is_absent() -> bool:
    """Whether the licensed font of the ``corporate`` identity is missing."""
    from epy_export._core._styles import _door

    try:
        _door.resolve_fonts(_door.load_layout("corporate"))
    except _door.door().AssetError as exc:
        return "font_arial_narrow" in str(exc)
    return False


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Skip, by name, a test that stops at the absent Arial Narrow.

    Only on a machine without the font, and only when the failure names it:
    where the font is installed nothing is changed.
    """
    outcome = yield
    report = outcome.get_result()
    error = call.excinfo.value if call.excinfo else None
    while error is not None and "font_arial_narrow" not in str(error):
        error = error.__cause__
    if report.failed and error is not None and _arial_narrow_is_absent():
        report.outcome = "skipped"
        report.longrepr = (
            str(item.path),
            item.location[1],
            "Skipped: requires the licensed font Arial Narrow",
        )
