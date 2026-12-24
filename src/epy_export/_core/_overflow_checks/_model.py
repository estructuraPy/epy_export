"""What an overflow is, and the one error every renderer raises for it."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

__all__ = ["LayoutOverflowError", "Overflow"]

_REPORTED = 20
"""How many overflows the error message lists before counting the rest."""


@dataclass(frozen=True)
class Overflow:
    """One element that crosses the area it was given.

    Attributes:
        page: 1-based page (or slide) number.
        kind: ``text``, ``image``, ``drawing``, ``annotation`` or the HTML
            tag of the element.
        excerpt: The text of the element, or its size when it has none.
        edge: ``left``, ``right``, ``top`` or ``bottom``.
        excess_mm: How far it crosses that edge, in millimetres.
    """

    page: int
    kind: str
    excerpt: str
    edge: str
    excess_mm: float

    def describe(self) -> str:
        """Return the overflow as one readable line."""
        return (
            f"page {self.page}: {self.kind} crosses the {self.edge} edge by "
            f"{self.excess_mm:.1f} mm: {self.excerpt!r}"
        )


class LayoutOverflowError(RuntimeError):
    """Raised when a rendered document has an element outside its area."""

    def __init__(self, source: str, overflows: Sequence[Overflow]) -> None:
        """Keep every overflow and name the first ones in the message."""
        self.source = source
        self.overflows = tuple(overflows)
        lines = [item.describe() for item in self.overflows[:_REPORTED]]
        rest = len(self.overflows) - len(lines)
        if rest > 0:
            lines.append(f"and {rest} more")
        super().__init__(
            f"{source}: {len(self.overflows)} element(s) overflow the page:\n"
            + "\n".join(lines)
        )
