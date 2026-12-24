"""The one guard that no rendered element leaves the area it was given."""

from __future__ import annotations

from epy_export._core._overflow_checks._dom import (
    dom_overflow_script,
    find_dom_overflows,
    require_dom_fits,
)
from epy_export._core._overflow_checks._model import (
    LayoutOverflowError,
    Overflow,
)
from epy_export._core._overflow_checks._pdf import (
    find_pdf_overflows,
    require_pdf_fits,
)

__all__ = [
    "LayoutOverflowError",
    "Overflow",
    "dom_overflow_script",
    "find_dom_overflows",
    "find_pdf_overflows",
    "require_dom_fits",
    "require_pdf_fits",
]
