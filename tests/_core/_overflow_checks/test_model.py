"""The error names each overflow and keeps them all."""

from __future__ import annotations

from epy_export.epy_suite_connect import LayoutOverflowError, Overflow


def test_the_error_keeps_every_overflow_and_names_the_first() -> None:
    items = [Overflow(3, "image", f"n{i}", "bottom", 4.25) for i in range(21)]
    error = LayoutOverflowError("doc.pdf", items)
    assert error.source == "doc.pdf"
    assert error.overflows == tuple(items)
    assert "page 3: image crosses the bottom edge by 4.2 mm" in str(error)
    assert str(error).endswith("and 1 more")
