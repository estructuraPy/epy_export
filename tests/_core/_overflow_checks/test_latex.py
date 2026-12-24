"""The LaTeX engine's own overfull boxes are the guard of a manuscript."""

from __future__ import annotations

import pytest

from epy_export.epy_suite_connect import (
    LayoutOverflowError,
    find_latex_overflows,
    require_latex_fits,
)

_LOG = r"""
Overfull \hbox (0.5pt too wide) in paragraph at lines 3--4
[1{pdftex.map}] [2]
Overfull \hbox (28.45pt too wide) detected at line 9
[]\OT1/cmr/m/n/10 alongtoken
Overfull \vbox (10.0pt too high) has occurred while \output is active []
"""


def test_overfull_boxes_beyond_the_tolerance_are_named() -> None:
    wide, tall = find_latex_overflows(_LOG)
    assert (wide.page, wide.kind, wide.edge) == (3, "LaTeX hbox", "right")
    assert wide.excess_mm == pytest.approx(10.0, abs=0.01)
    assert "detected at line 9" in wide.excerpt and "along" in wide.excerpt
    assert (tall.kind, tall.edge) == ("LaTeX vbox", "bottom")
    with pytest.raises(LayoutOverflowError, match="LaTeX hbox"):
        require_latex_fits(_LOG, source="paper.pdf")


def test_a_clean_log_passes() -> None:
    require_latex_fits("Output written on a.pdf (1 page).", source="a.pdf")
