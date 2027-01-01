"""The PDF guard names every element that crosses the content area."""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

import pymupdf
import pytest

from epy_export.epy_suite_connect import (
    DECORATION_LAYER,
    FRAME_LAYER,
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


def _shape(
    box_mm: tuple[float, float, float, float], *, layer: str = ""
) -> Callable[[Any], object]:
    def draw(page: Any) -> None:
        oc = page.parent.add_ocg(layer) if layer else 0
        rect = pymupdf.Rect(*(value * _PT for value in box_mm))
        page.draw_rect(rect, color=(0, 0, 0), width=0.3, oc=oc)

    return draw


def test_tagged_page_art_may_reach_its_declared_bleed(tmp_path: Path) -> None:
    art = _shape((-7, -5, 120, 60), layer=DECORATION_LAYER)
    path = _pdf(tmp_path / "art.pdf", art)
    assert _find(path, decoration_bleed_mm=8.0) == []
    assert [o.edge for o in _find(path, decoration_bleed_mm=2.0)] == ["left"]


def test_tagged_page_art_without_a_declared_bleed_is_content(
    tmp_path: Path,
) -> None:
    art = _shape((10, 100, 120, 130), layer=DECORATION_LAYER)
    path = _pdf(tmp_path / "undeclared.pdf", art)
    assert [o.kind for o in _find(path)] == ["drawing"]


@pytest.mark.parametrize(
    "draw",
    [
        _shape((100, 100, 240, 100.4)),
        _shape((10, 100, 190, 180), layer="chart"),
        _image((100, 100, 230, 150)),
        _text(150, 100, "w" * 40),
    ],
    ids=["table-rule", "chart", "picture", "text"],
)
def test_a_declared_bleed_exempts_only_the_page_art(
    tmp_path: Path, draw: Callable[[Any], object]
) -> None:
    path = _pdf(tmp_path / "content.pdf", draw)
    with pytest.raises(LayoutOverflowError):
        require_pdf_fits(
            path,
            margins_mm=_MARGINS,
            two_sided=False,
            decoration_bleed_mm=200.0,
        )


@pytest.mark.parametrize(
    ("box_mm", "edges"),
    [
        ((27, 15, 200, 280), []),
        ((27, 100, 120, 288), ["bottom"]),
        ((-5, 100, 120, 130), ["left"]),
    ],
    ids=["within-reach", "into-the-footer", "off-sheet"],
)
def test_a_frame_may_reach_only_so_far_past_the_content_area(
    tmp_path: Path,
    box_mm: tuple[float, float, float, float],
    edges: list[str],
) -> None:
    path = _pdf(tmp_path / "frame.pdf", _shape(box_mm, layer=FRAME_LAYER))
    assert [o.edge for o in _find(path, frame_reach_mm=5.0)] == edges


def test_a_frame_flush_with_the_sheet_is_still_a_bleed(tmp_path: Path) -> None:
    rule = _shape((0, 100, 210, 100.2), layer=FRAME_LAYER)
    path = _pdf(tmp_path / "grid.pdf", rule)
    assert _find(path, frame_reach_mm=2.0) == []


def _clipped(
    clip_mm: tuple[float, float, float, float],
    line_mm: tuple[float, float, float, float],
) -> Callable[[Any], object]:
    """A rule drawn under a rectangular clipping path, in PDF operators."""

    def draw(page: Any) -> None:
        height = page.rect.height
        x0, y0, x1, y1 = (value * _PT for value in clip_mm)
        a, b, c, d = (value * _PT for value in line_mm)
        stream = (
            f"q {x0} {height - y1} {x1 - x0} {y1 - y0} re W n "
            f"{a} {height - b} m {c} {height - d} l S Q"
        )
        page.draw_line((0, 0), (0, 0), stroke_opacity=0)
        document = page.parent
        xref = page.get_contents()[0]
        document.update_stream(xref, stream.encode())

    return draw


def test_what_a_clipping_path_hides_is_not_measured(tmp_path: Path) -> None:
    rule = _clipped((40, 40, 180, 200), (-80, 100, 300, 120))
    assert _find(_pdf(tmp_path / "cut.pdf", rule)) == []


def test_a_clipping_path_past_the_area_hides_nothing(tmp_path: Path) -> None:
    rule = _clipped((0, 40, 210, 200), (100, 100, 204, 100))
    found = _find(_pdf(tmp_path / "shown.pdf", rule))
    assert [(o.kind, o.edge) for o in found] == [("drawing", "right")]


def test_a_path_wholly_outside_its_clip_is_dropped(tmp_path: Path) -> None:
    rule = _clipped((40, 40, 80, 80), (-60, 100, -20, 100))
    assert _find(_pdf(tmp_path / "gone.pdf", rule)) == []


def _initial(letter: str, *, embedded: bool = True) -> Callable[[Any], object]:
    """A large initial set on the bottom line of the content area (277 mm)."""

    def draw(page: Any) -> None:
        name = "helv"
        if embedded:
            name = "initial"
            page.insert_font(name, fontbuffer=pymupdf.Font("helv").buffer)
        at = (60 * _PT, 277 * _PT)
        page.insert_text(at, letter, fontsize=120, fontname=name)

    return draw


def test_a_letter_without_a_descender_ends_on_its_baseline(
    tmp_path: Path,
) -> None:
    path = _pdf(tmp_path / "b.pdf", _initial("B"))
    assert _find(path) == []


@pytest.mark.parametrize("letter", ["Q", "p"])
def test_the_descender_of_a_glyph_past_the_margin_is_refused(
    tmp_path: Path, letter: str
) -> None:
    path = _pdf(tmp_path / "q.pdf", _initial(letter))
    assert [(o.kind, o.edge) for o in _find(path)] == [("text", "bottom")]


def test_a_font_without_outlines_is_held_to_the_usual_descent(
    tmp_path: Path,
) -> None:
    path = _pdf(tmp_path / "base14.pdf", _initial("B", embedded=False))
    assert [o.edge for o in _find(path)] == ["bottom"]


def test_the_ink_of_one_line_is_read_among_the_others_of_the_page(
    tmp_path: Path,
) -> None:
    """Spaces have no ink, and other lines and sizes are not this one."""

    def draw(page: Any) -> None:
        _initial("B B")(page)
        f = "initial"
        page.insert_text((150 * _PT, 277 * _PT), "Q", fontsize=40, fontname=f)
        page.insert_text((60 * _PT, 100 * _PT), "p", fontsize=120, fontname=f)
        page.insert_text((175 * _PT, 277 * _PT), "Q", fontsize=120, fontname=f)

    found = _find(_pdf(tmp_path / "lines.pdf", draw))
    assert {o.excerpt for o in found} == {"Q"}


def test_a_clip_ends_with_the_group_of_drawings_that_set_it(
    tmp_path: Path,
) -> None:
    def after(page: Any) -> None:
        _clipped((40, 40, 80, 80), (50, 60, 70, 60))(page)
        _shape((100, 100, 205, 100.4))(page)

    found = _find(_pdf(tmp_path / "after.pdf", after))
    assert [o.edge for o in found] == ["right"]


def _title(angle: float, x: float, y: float) -> Callable[[Any], object]:
    """A large title whose baseline starts at ``(x, y)`` mm, turned."""

    def draw(page: Any) -> None:
        page.insert_font("title", fontbuffer=pymupdf.Font("helv").buffer)
        at = pymupdf.Point(x * _PT, y * _PT)
        turn = (at, pymupdf.Matrix(angle))
        page.insert_text(at, "Atlp", fontsize=48, fontname="title", morph=turn)

    return draw


def _inked(path: Path) -> tuple[float, float, float, float]:
    """The box in mm of the dark pixels of the first page, as rendered."""
    with pymupdf.open(path) as document:
        pixmap = document[0].get_pixmap(dpi=254, colorspace=pymupdf.csGRAY)
    mask = bytes(value < 128 for value in range(256))
    samples = pixmap.samples
    across: list[int] = []
    down: list[int] = []
    for y in range(pixmap.height):
        start = y * pixmap.stride
        row = samples[start : start + pixmap.width].translate(mask)
        first = row.find(1)
        if first >= 0:
            across += (first, row.rfind(1))
            down.append(y)
    return min(across) / 10, down[0] / 10, max(across) / 10, down[-1] / 10


@pytest.mark.parametrize("past", [-0.4, 1.5], ids=["inside", "past"])
@pytest.mark.parametrize("edge", ["left", "top", "right", "bottom"])
@pytest.mark.parametrize("angle", [0, 90, -90, 180, 4, -4])
def test_a_title_in_any_direction_is_held_by_its_ink(
    tmp_path: Path, angle: float, edge: str, past: float
) -> None:
    """The rendered ink, not the font's box, decides on every side."""
    probe = _inked(_pdf(tmp_path / "probe.pdf", _title(angle, 105, 150)))
    side = ("left", "top", "right", "bottom").index(edge)
    limit = (30.0, 20.0, 195.0, 277.0)[side]
    at = [105.0, 150.0]
    at[side % 2] += limit + (past if side > 1 else -past) - probe[side]
    path = _pdf(tmp_path / "title.pdf", _title(angle, *at))
    found = [(o.kind, o.edge) for o in _find(path)]
    assert found == ([("text", edge)] if past > 0 else [])
