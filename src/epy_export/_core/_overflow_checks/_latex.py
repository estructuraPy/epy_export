"""Find the boxes a LaTeX engine could not fit, in its own log.

A journal class sets its own margins, so a LaTeX manuscript is asked what
did not fit instead of being measured: every ``Overfull`` box is text, a
table or an equation that left its column or its page.
"""

from __future__ import annotations

import re

from epy_export._core._overflow_checks._model import (
    LayoutOverflowError,
    Overflow,
)

__all__ = ["find_latex_overflows", "require_latex_fits"]

_MM_PER_TEX_PT = 25.4 / 72.27
_TOLERANCE_MM = 0.7

_EVENT = re.compile(
    r"\[(?P<page>\d+)(?=[\s\]{<])"
    r"|Overfull \\(?P<box>[hv])box \((?P<points>[\d.]+)pt too "
    r"(?:wide|high)\)(?P<where>[^\n]*)(?:\n(?!\[\d)(?P<text>[^\n]*))?"
)


def find_latex_overflows(log: str) -> list[Overflow]:
    """Return every overfull box of a LaTeX log beyond the tolerance.

    Args:
        log: The engine's log text.

    Returns:
        The overflows in log order, each on the page being set when the
        engine reported it.
    """
    shipped = 0
    found: list[Overflow] = []
    for event in _EVENT.finditer(log):
        if event["page"] is not None:
            shipped = int(event["page"])
            continue
        excess = float(event["points"]) * _MM_PER_TEX_PT
        if excess <= _TOLERANCE_MM:
            continue
        wide = event["box"] == "h"
        excerpt = (event["text"] or "").strip() if wide else ""
        found.append(
            Overflow(
                shipped + 1,
                f"LaTeX {event['box']}box",
                f"{event['where'].strip()} {excerpt}".strip()[:120],
                "right" if wide else "bottom",
                excess,
            )
        )
    return found


def require_latex_fits(log: str, *, source: str) -> None:
    """Raise when the engine reported a box that did not fit.

    Raises:
        LayoutOverflowError: Naming page, box, place and overshoot.
    """
    overflows = find_latex_overflows(log)
    if overflows:
        raise LayoutOverflowError(source, overflows)
