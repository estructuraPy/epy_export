"""The PDF guard names every element that crosses the content area."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pymupdf
import pytest

from epy_export.epy_suite_connect import (
    LayoutOverflowError,
    find_pdf_overflows,
    require_pdf_fits,
)

_MARGINS = (20.0, 20.0, 30.0, 15.0)
_PT = 72.0 / 25.4


def _pdf(path: Path, *draws: Callable[[Any], object], pages: int = 1) -> Path:
    document = pymupdf.open()
    for _ in range(pages):
        document.new_page(width=210 * _PT, height=297 * _PT)
    for draw in draws:
        draw(document[pages - 1])
    document.save(path)
    document.close()
    return path


def _find(path: Path, *, two_sided: bool = False, **kwargs: Any) -> list[Any]:
    return find_pdf_overflows(
        path, margins_mm=_MARGINS, two_sided=two_sided, **kwargs
    )


def _text(x_mm: float, y_mm: float, text: str) -> Callable[[Any], object]:
    return lambda page: page.insert_text((x_mm * _PT, y_mm * _PT), text)


def _image(
    box_mm: tuple[float, float, float, float],
) -> Callable[[Any], object]:
    def draw(page: Any) -> None:
        pixmap = pymupdf.Pixmap(pymupdf.csRGB, pymupdf.IRect(0, 0, 8, 8))
        pixmap.clear_with(120)
        rect = pymupdf.Rect(*(value * _PT for value in box_mm))
        page.insert_image(rect, pixmap=pixmap, keep_proportion=False)

    return draw


def test_content_and_margin_bands_pass(tmp_path: Path) -> None:
    path = _pdf(
        tmp_path / "ok.pdf",
        _text(30, 40, "body"),
        _text(30, 10, "running header"),
        _text(30, 290, "7"),
        _text(5, 100, "side"),
        _image((30, 50, 190, 90)),
    )
    require_pdf_fits(path, margins_mm=_MARGINS, two_sided=False)


def test_long_token_is_named(tmp_path: Path) -> None:
    path = _pdf(tmp_path / "long.pdf", _text(100, 100, "x" * 90))
    found = _find(path)
    assert [(o.page, o.kind, o.edge) for o in found] == [(1, "text", "right")]
    with pytest.raises(
        LayoutOverflowError, match="right edge by .* mm"
    ) as error:
        require_pdf_fits(path, margins_mm=_MARGINS, two_sided=False)
    assert error.value.overflows == tuple(found)


def test_oversized_image_and_table_are_named(tmp_path: Path) -> None:
    def table(page: Any) -> None:
        page.draw_rect(pymupdf.Rect(30 * _PT, 100 * _PT, 205 * _PT, 130 * _PT))

    path = _pdf(tmp_path / "big.pdf", _image((30, 200, 190, 295)), table)
    assert sorted((o.kind, o.edge) for o in _find(path)) == [
        ("drawing", "right"),
        ("image", "bottom"),
    ]


def test_annotation_is_checked(tmp_path: Path) -> None:
    def note(page: Any) -> None:
        page.add_freetext_annot(
            pymupdf.Rect(150 * _PT, 100 * _PT, 208 * _PT, 110 * _PT), "note"
        )

    found = _find(_pdf(tmp_path / "annot.pdf", note))
    assert "annotation" in {o.kind for o in found}


def test_backgrounds_and_invisible_paths_pass(tmp_path: Path) -> None:
    def paint(page: Any) -> None:
        page.draw_rect(page.rect, color=None, fill=(0.9, 0.9, 0.8))
        white = pymupdf.Rect(20 * _PT, 100 * _PT, 205 * _PT, 130 * _PT)
        page.draw_rect(white, color=None, fill=(1, 1, 1))

    require_pdf_fits(
        _pdf(tmp_path / "bg.pdf", paint),
        margins_mm=_MARGINS,
        two_sided=False,
    )


def test_off_sheet_is_reported_even_on_a_bleed_page(tmp_path: Path) -> None:
    path = _pdf(tmp_path / "off.pdf", _image((100, 100, 230, 150)))
    found = _find(path, bleed_pages=(1,))
    assert [(o.kind, o.edge) for o in found] == [("image", "right")]


def test_bleed_page_may_cross_the_margins(tmp_path: Path) -> None:
    path = _pdf(tmp_path / "cover.pdf", _image((5, 100, 100, 150)))
    assert _find(path, bleed_pages=(1,)) == []
    assert _find(path) != []


def test_two_sided_pages_mirror_the_margins(tmp_path: Path) -> None:
    # 185 mm is inside an odd page (outer 15) and outside an even one (30).
    path = _pdf(tmp_path / "two.pdf", _image((100, 100, 190, 150)), pages=2)
    assert _find(path) == []
    assert [o.page for o in _find(path, two_sided=True)] == [2]


def test_message_counts_what_it_does_not_list(tmp_path: Path) -> None:
    draws = [_text(150, 30 + 8 * i, "w" * 40) for i in range(23)]
    path = _pdf(tmp_path / "many.pdf", *draws)
    with pytest.raises(LayoutOverflowError, match="and 3 more"):
        require_pdf_fits(path, margins_mm=_MARGINS, two_sided=False)


def test_a_missing_file_is_refused(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        _find(tmp_path / "none.pdf")


def test_rotated_text_is_measured_and_blank_spans_skipped(
    tmp_path: Path,
) -> None:
    def rotated(page: Any) -> None:
        page.insert_text((100 * _PT, 60 * _PT), "vertical label", rotate=90)

    path = _pdf(
        tmp_path / "rot.pdf",
        rotated,
        _text(100, 100, "     "),
        _text(100, 120, "a"),
    )
    assert _find(path) == []


def test_a_shape_flush_with_the_sheet_edge_is_a_declared_bleed(
    tmp_path: Path,
) -> None:
    path = _pdf(tmp_path / "stripe.pdf", _image((0, 50, 60, 200)))
    assert _find(path) == []
