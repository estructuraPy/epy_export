"""The one guard that no rendered element leaves the area it was given."""

from __future__ import annotations

from epy_export._core._overflow_checks._dom import (
    dom_fit_script,
    dom_overflow_script,
    find_dom_overflows,
    fit_dom_elements,
    require_dom_fits,
)
from epy_export._core._overflow_checks._latex import (
    find_latex_overflows,
    require_latex_fits,
)
from epy_export._core._overflow_checks._model import (
    LayoutOverflowError,
    Overflow,
)
from epy_export._core._overflow_checks._pdf import (
    DECORATION_LAYER,
    FRAME_LAYER,
    find_pdf_overflows,
    require_pdf_fits,
)

__all__ = [
    "DECORATION_LAYER",
    "FRAME_LAYER",
    "LayoutOverflowError",
    "Overflow",
    "dom_fit_script",
    "dom_overflow_script",
    "find_dom_overflows",
    "find_pdf_overflows",
    "fit_dom_elements",
    "require_latex_fits",
    "find_latex_overflows",
    "require_dom_fits",
    "require_pdf_fits",
]
