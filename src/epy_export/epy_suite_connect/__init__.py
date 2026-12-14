"""The boundary through which this library reaches its sibling engines.

Everything under here names epy_reports, epy_slides, epy_papers or
epy_docs. Nothing outside it does. That is the suite's own convention
(``epy_suite_connect`` is the sole cross-library boundary), and here it
carries its full weight: this library exists to BE that boundary for the
four applications, so the line has to be visible.

The three concerns are separated as the standard describes: what an
engine is (``_contract``), which engines exist (``_data``), and how each
one is actually driven (``_adapters``). One adapter per producing
sibling is what let the dispatcher stop asking which engine it was
holding.

``_contract`` also holds the application hand-off (``_handoff``): how
one ePy application resolves and launches another, and the versioned
request envelope it passes. It is stdlib-only, so a core library can use
it without Qt or a provider SDK; ``tests/test_import_isolation.py`` keeps
it that way.
"""

from __future__ import annotations

from epy_export.epy_suite_connect._contract._handoff import (
    CONTRACT_VERSION,
    Handoff,
    HandoffError,
    available,
    command,
    handoff,
    open_app,
)

__all__ = [
    "CONTRACT_VERSION",
    "Handoff",
    "HandoffError",
    "available",
    "command",
    "get_suite_info",
    "handoff",
    "open_app",
]


def get_suite_info() -> dict[str, str]:
    """Return package metadata for the cross-suite registry."""
    import epy_export as _pkg  # noqa: PLC0415

    return {
        "pkg": "epy_export",
        "version": getattr(_pkg, "__version__", "0.0.0"),
        "author": getattr(_pkg, "__author__", ""),
    }
