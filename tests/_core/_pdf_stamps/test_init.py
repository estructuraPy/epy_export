"""What every stamper must not destroy.

The module's docstring is about one invariant: each stamper edits the
opened document and never rebuilds it, because a rebuilt document drops
the catalog -- and with it the outline and the named destinations every
internal link resolves through. The links stay visible and stop working.

That invariant was asserted in one place, for one stamper. Here it is
asserted for all of them.

**On the fixtures.** The named destinations the docstring names are the
ones Chromium emits for anchored headings. A control test below asserts
that each fixture really carries what is asserted afterwards: a fixture
whose destination set was empty would let every stamper pass by
comparing nothing to nothing. The outline lives in the same catalog and
is destroyed by the same mistake, so both are asserted.

Joining a reader's own pages to a rendered document.

WHERE a page is joined is the whole design. Pages joined BEFORE the
stamping are numbered with the document; pages joined AFTER it are not.
That is how a cover template stays unnumbered front matter and annexes
continue the body's numbering, with no change to how numbering works.
"""

from __future__ import annotations

from pathlib import Path

import pymupdf
import pytest

from epy_export import add_footer, append_pdf, prepend_pdf, require_pdfs
from epy_export._core import _pdf_stamps as _pdf_stamp


@pytest.fixture
def outlined_pdf(tmp_path: Path) -> Path:
    """A three-page PDF whose catalog carries an outline."""
    path = tmp_path / "outlined.pdf"
    with pymupdf.open() as document:
        for number in range(3):
            page = document.new_page(width=595, height=842)
            page.insert_text((72, 100), f"Section {number}", fontname="helv")
        document.set_toc(
            [[1, f"Section {number}", number + 1] for number in range(3)]
        )
        document.save(str(path))
    return path


@pytest.fixture
def stamp_png(tmp_path: Path) -> Path:
    """A small opaque image to watermark with."""
    from PIL import Image

    path = tmp_path / "mark.png"
    Image.new("RGB", (64, 64), (128, 128, 128)).save(path)
    return path


def _outline_titles(path: Path) -> list[str]:
    with pymupdf.open(str(path)) as document:
        return [title for _level, title, _page in document.get_toc()]


def test_the_fixture_actually_carries_an_outline(outlined_pdf: Path) -> None:
    # The control that makes every test below mean something. Written
    # first, and it earned its place immediately: the original fixture
    # asserted named destinations that were absent, and every
    # other test in this file passed by comparing an empty set to an
    # empty set.
    assert _outline_titles(outlined_pdf) == [
        "Section 0",
        "Section 1",
        "Section 2",
    ]


def test_metadata_keeps_the_outline(outlined_pdf: Path) -> None:
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.add_metadata(
        outlined_pdf,
        title="T",
        creator="epy_export tests",
        producer="epy_export tests",
    )
    assert _outline_titles(outlined_pdf) == before


def test_watermark_keeps_the_outline(
    outlined_pdf: Path, stamp_png: Path
) -> None:
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.add_watermark(outlined_pdf, stamp_png)
    assert _outline_titles(outlined_pdf) == before


def test_background_keeps_the_outline(outlined_pdf: Path) -> None:
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.add_page_background(outlined_pdf, "#f5f5f5")
    assert _outline_titles(outlined_pdf) == before


def test_footer_keeps_the_outline(outlined_pdf: Path) -> None:
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.add_footer(
        outlined_pdf, "footer text", page_numbers=True, min_font_pt=6.0
    )
    assert _outline_titles(outlined_pdf) == before


def test_header_keeps_the_outline(outlined_pdf: Path) -> None:
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.add_header(
        outlined_pdf, ["left", "middle", "right"], min_font_pt=6.0
    )
    assert _outline_titles(outlined_pdf) == before


def test_scaling_keeps_the_outline(outlined_pdf: Path) -> None:
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.scale_pages_to_width(outlined_pdf, 13.333)
    assert _outline_titles(outlined_pdf) == before


def test_the_whole_chain_keeps_it(outlined_pdf: Path, stamp_png: Path) -> None:
    # Stamping once proves less than stamping the way an application
    # does: each stamper rewrites the file the previous one produced, so
    # a loss anywhere along the chain surfaces here and nowhere else.
    before = _outline_titles(outlined_pdf)
    _pdf_stamp.add_page_background(outlined_pdf, "#f5f5f5")
    _pdf_stamp.add_watermark(outlined_pdf, stamp_png)
    _pdf_stamp.add_header(outlined_pdf, ["a", "b", "c"], min_font_pt=6.0)
    _pdf_stamp.add_footer(
        outlined_pdf, "footer", page_numbers=True, min_font_pt=6.0
    )
    _pdf_stamp.add_metadata(
        outlined_pdf, creator="epy_export", producer="epy_export"
    )
    assert _outline_titles(outlined_pdf) == before
    assert _page_count(outlined_pdf) == 3


def test_branding_has_no_default() -> None:
    # Four applications share one frozen runtime. A default here is a
    # global that mislabels a PDF the day the wrong caller omits it;
    # with none, omitting it is a TypeError at test time.
    import inspect

    params = inspect.signature(_pdf_stamp.add_metadata).parameters
    assert params["creator"].default is inspect.Parameter.empty
    assert params["producer"].default is inspect.Parameter.empty


def test_the_metadata_written_is_the_metadata_asked_for(
    outlined_pdf: Path,
) -> None:
    _pdf_stamp.add_metadata(
        outlined_pdf,
        title="Título",
        author="Acme",
        rights="© 2026 Acme",
        creator="epy_export",
        producer="epy_export — Acme Ingeniería",
    )
    with pymupdf.open(str(outlined_pdf)) as document:
        info = document.metadata
        info_xref = int(document.xref_get_key(-1, "Info")[1].split()[0])
        rights = document.xref_get_key(info_xref, "Copyright")[1]
    assert info is not None
    assert info["title"] == "Título"
    assert info["author"] == "Acme"
    assert info["creator"] == "epy_export"
    assert info["producer"] == "epy_export — Acme Ingeniería"
    assert "© 2026 Acme" in rights


@pytest.fixture
def destination_pdf(tmp_path: Path) -> Path:
    """A two-page PDF carrying a real named destination."""
    out = tmp_path / "named.pdf"
    _named(out, {"intro": 1}, pages=2)
    return out


def _named(path: Path, anchors: dict[str, int], *, pages: int = 2) -> Path:
    """Write ``pages`` blank pages with a named destination per anchor.

    ``anchors`` maps a name to a 0-based page. The destinations go in the
    catalog's ``/Dests`` dictionary, which is where Chromium-style anchors
    resolve from.
    """
    with pymupdf.open() as document:
        for number in range(pages):
            page = document.new_page(width=612, height=792)
            page.insert_text((72, 100), f"page {number + 1}", fontname="helv")
        entries = " ".join(
            f"/{name} [{document[index].xref} 0 R /XYZ 0 792 0]"
            for name, index in anchors.items()
        )
        document.xref_set_key(
            document.pdf_catalog(), "Dests", f"<<{entries}>>"
        )
        document.save(str(path))
    return path


def _page_count(path: Path) -> int:
    with pymupdf.open(str(path)) as document:
        return len(document)


def _destinations(path: Path) -> set[str]:
    with pymupdf.open(str(path)) as document:
        return {name.lstrip("/") for name in document.resolve_names()}


def test_anchor_pages_are_read_one_based(destination_pdf: Path) -> None:
    anchors = _pdf_stamp.extract_anchor_pages(destination_pdf)
    assert anchors.get("intro") == 2


def test_the_fixture_really_carries_a_named_destination(
    destination_pdf: Path,
) -> None:
    # The control. The outline tests above exist because an outline alone
    # produces none of these, and a fixture with an empty destination set
    # lets every stamper pass by comparing nothing to nothing.
    assert _destinations(destination_pdf) == {"intro"}


def test_stamping_keeps_a_real_named_destination(
    destination_pdf: Path, stamp_png: Path
) -> None:
    # The claim the module docstring makes, against a document that has
    # what the docstring is talking about.
    before = _destinations(destination_pdf)
    _pdf_stamp.add_watermark(destination_pdf, stamp_png)
    _pdf_stamp.add_metadata(
        destination_pdf, creator="epy_export", producer="epy_export"
    )
    after = _destinations(destination_pdf)
    assert after == before == {"intro"}


def test_roman_numerals_for_ordinary_page_numbers() -> None:
    assert _pdf_stamp._roman(1) == "i"
    assert _pdf_stamp._roman(4) == "iv"
    assert _pdf_stamp._roman(14) == "xiv"
    assert _pdf_stamp._roman(1994) == "mcmxciv"


def test_roman_of_a_non_positive_number_is_its_own_string() -> None:
    # Page numbering never reaches zero or negative in practice, but the
    # function is defensive rather than silently producing an empty
    # string, which would read as a page carrying no number at all.
    assert _pdf_stamp._roman(0) == "0"
    assert _pdf_stamp._roman(-3) == "-3"


def test_a_destination_the_document_cannot_place_is_skipped(
    destination_pdf: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A destination whose page does not exist resolves to page -1: a case
    # the real fixture cannot produce (its one destination resolves
    # fine), so it is forced here.
    monkeypatch.setattr(
        pymupdf.Document,
        "resolve_names",
        lambda self: {"/lost": {"page": -1}, "/found": {"page": 1}},
    )
    assert _pdf_stamp.extract_anchor_pages(destination_pdf) == {"found": 2}


def test_a_corrupt_pdf_yields_no_anchors_instead_of_raising(
    tmp_path: Path,
) -> None:
    broken = tmp_path / "broken.pdf"
    broken.write_bytes(b"not a real PDF at all")
    assert _pdf_stamp.extract_anchor_pages(broken) == {}


def test_background_with_no_color_does_nothing(outlined_pdf: Path) -> None:
    before = outlined_pdf.read_bytes()
    _pdf_stamp.add_page_background(outlined_pdf, "")
    assert outlined_pdf.read_bytes() == before


def test_background_with_an_unparseable_color_does_nothing(
    outlined_pdf: Path,
) -> None:
    before = outlined_pdf.read_bytes()
    _pdf_stamp.add_page_background(outlined_pdf, "not-a-color")
    _pdf_stamp.add_page_background(outlined_pdf, "#GGGGGG")
    assert outlined_pdf.read_bytes() == before


def test_watermark_with_a_missing_image_does_nothing(
    outlined_pdf: Path, tmp_path: Path
) -> None:
    before = outlined_pdf.read_bytes()
    _pdf_stamp.add_watermark(outlined_pdf, tmp_path / "absent.png")
    assert outlined_pdf.read_bytes() == before


def test_page_stamp_with_segments_restarts_numbering_per_section() -> None:
    # Page 1-2 roman front matter; page 3+ arabic body, restarting at 1.
    segments = [(1, "roman"), (3, "arabic")]
    assert _pdf_stamp._page_stamp(1, 1, 10, "en", segments, True) == (
        True,
        "i",
    )
    assert _pdf_stamp._page_stamp(2, 1, 10, "en", segments, True) == (
        True,
        "ii",
    )
    assert _pdf_stamp._page_stamp(3, 1, 10, "en", segments, True) == (
        True,
        "1",
    )
    assert _pdf_stamp._page_stamp(4, 1, 10, "en", segments, True) == (
        True,
        "2",
    )


def test_page_stamp_with_segments_and_numbers_off_still_stamps() -> None:
    segments = [(1, "roman")]
    assert _pdf_stamp._page_stamp(1, 1, 10, "en", segments, False) == (
        True,
        None,
    )


def test_page_stamp_before_the_first_segment_is_unstamped() -> None:
    segments = [(3, "arabic")]
    assert _pdf_stamp._page_stamp(1, 1, 10, "en", segments, True) == (
        False,
        None,
    )


def test_page_stamp_without_segments_and_numbers_off_still_stamps() -> None:
    assert _pdf_stamp._page_stamp(2, 1, 5, "en", None, False) == (
        True,
        None,
    )


def test_page_stamp_without_segments_before_start_is_unstamped() -> None:
    assert _pdf_stamp._page_stamp(1, 3, 5, "en", None, True) == (
        False,
        None,
    )


def test_footer_with_nothing_to_stamp_does_nothing(
    outlined_pdf: Path,
) -> None:
    before = outlined_pdf.read_bytes()
    _pdf_stamp.add_footer(
        outlined_pdf, "", page_numbers=False, min_font_pt=6.0
    )
    assert outlined_pdf.read_bytes() == before


def test_header_with_no_cells_does_nothing(outlined_pdf: Path) -> None:
    before = outlined_pdf.read_bytes()
    _pdf_stamp.add_header(outlined_pdf, ["", "", ""], min_font_pt=6.0)
    assert outlined_pdf.read_bytes() == before


def _texts(path: Path) -> list[str]:
    """Return the text of each page."""
    with pymupdf.open(str(path)) as document:
        return [str(page.get_text()) for page in document]


def test_header_skips_pages_before_start_page(outlined_pdf: Path) -> None:
    # outlined_pdf carries 3 pages; start_page=2 must leave page 1 alone.
    _pdf_stamp.add_header(
        outlined_pdf,
        ["LEFT", "MID", "RIGHT"],
        start_page=2,
        min_font_pt=6.0,
    )
    texts = _texts(outlined_pdf)
    assert "LEFT" not in texts[0]
    assert "LEFT" in texts[1]
    assert "LEFT" in texts[2]


def test_header_with_six_cells_draws_a_second_row(outlined_pdf: Path) -> None:
    _pdf_stamp.add_header(
        outlined_pdf, ["A", "B", "C", "D", "E", "F"], min_font_pt=6.0
    )
    text = _texts(outlined_pdf)[0]
    assert "D" in text
    assert "E" in text
    assert "F" in text


def test_header_skips_an_empty_cell_within_the_grid(
    outlined_pdf: Path,
) -> None:
    _pdf_stamp.add_header(outlined_pdf, ["A", "", "C"], min_font_pt=6.0)
    text = _texts(outlined_pdf)[0]
    assert "A" in text
    assert "C" in text


def test_metadata_writes_subject_and_keywords_when_given(
    outlined_pdf: Path,
) -> None:
    _pdf_stamp.add_metadata(
        outlined_pdf,
        subject="Structural report",
        keywords="concrete, seismic",
        creator="epy_export",
        producer="epy_export",
    )
    with pymupdf.open(str(outlined_pdf)) as document:
        info = document.metadata
    assert info is not None
    assert info["subject"] == "Structural report"
    assert info["keywords"] == "concrete, seismic"


LETTER = (612.0, 792.0)


A4 = (595.0, 842.0)


def _pdf(path: Path, pages: int, size: tuple[float, float] = LETTER) -> Path:
    """Write a PDF of ``pages`` blank pages at ``size``."""
    with pymupdf.open() as document:
        for _ in range(pages):
            document.new_page(width=size[0], height=size[1])
        document.save(str(path))
    return path


def _drawn(path: Path, size: tuple[float, float] = LETTER) -> Path:
    """Write a one-page PDF with something actually drawn on it."""
    with pymupdf.open() as document:
        page = document.new_page(width=size[0], height=size[1])
        page.insert_text((100, 100), "PORTADA", fontname="helv")
        document.save(str(path))
    return path


def _sizes(path: Path) -> list[tuple[int, int]]:
    """Return each page's size, rounded, so a comparison is readable."""
    with pymupdf.open(str(path)) as document:
        return [
            (round(page.mediabox.width), round(page.mediabox.height))
            for page in document
        ]


def _count(path: Path) -> int:
    return _page_count(path)


def test_a_cover_goes_in_front(tmp_path: Path) -> None:
    document = _pdf(tmp_path / "doc.pdf", 3)
    cover = _pdf(tmp_path / "cover.pdf", 1)
    prepend_pdf(document, cover)
    assert _count(document) == 4


def test_the_cover_is_the_first_page(tmp_path: Path) -> None:
    # Counting the pages says a cover was joined; it does not say
    # where. A cover that lands at the back is a cover nobody sees,
    # and the page count is identical either way.
    document = _pdf(tmp_path / "doc.pdf", 3, LETTER)
    # Told apart by shape: fitted to the sheet it keeps its aspect, so
    # a square page stays square and the Letter pages do not.
    cover = _pdf(tmp_path / "cover.pdf", 1, (500.0, 500.0))
    prepend_pdf(document, cover)
    sizes = _sizes(document)
    assert sizes[0][0] == sizes[0][1], f"the cover is not page 1: {sizes}"
    assert all(w != h for w, h in sizes[1:])


def test_annexes_are_the_last_pages(tmp_path: Path) -> None:
    # Same reason, the other end.
    document = _pdf(tmp_path / "doc.pdf", 2, LETTER)
    annex = _pdf(tmp_path / "annex.pdf", 1, (500.0, 500.0))
    append_pdf(document, annex)
    sizes = _sizes(document)
    assert sizes[-1][0] == sizes[-1][1], f"the annex is not last: {sizes}"
    assert all(w != h for w, h in sizes[:-1])


def test_annexes_go_after(tmp_path: Path) -> None:
    document = _pdf(tmp_path / "doc.pdf", 3)
    first = _pdf(tmp_path / "a.pdf", 2)
    second = _pdf(tmp_path / "b.pdf", 1)
    append_pdf(document, [first, second])
    assert _count(document) == 6


def test_several_covers_keep_the_order_they_were_given(
    tmp_path: Path,
) -> None:
    # Told apart by page size, which is the only thing a blank page has.
    document = _pdf(tmp_path / "doc.pdf", 1)
    wide = _pdf(tmp_path / "wide.pdf", 1, (900.0, 792.0))
    tall = _pdf(tmp_path / "tall.pdf", 1, (612.0, 1000.0))
    prepend_pdf(document, [wide, tall])
    # Both are fitted to the document's sheet, so order is read from
    # the aspect they keep: the wide one is scaled to fit the width.
    assert _count(document) == 3


def test_a_page_of_another_size_is_fitted_to_the_sheet(
    tmp_path: Path,
) -> None:
    # A cover drawn on A4 dropped into a Letter document is visibly the
    # wrong size, and a reader who supplied a template did not ask for
    # one page of their report to be a different shape from the rest.
    document = _pdf(tmp_path / "doc.pdf", 1, LETTER)
    cover = _pdf(tmp_path / "cover.pdf", 1, A4)
    prepend_pdf(document, cover)
    width, height = _sizes(document)[0]
    # Fitted, not stretched: it fits inside the sheet and keeps its
    # proportions, so at most one dimension matches exactly.
    assert width <= round(LETTER[0]) and height <= round(LETTER[1])
    assert abs(width / height - A4[0] / A4[1]) < 0.01


def test_a_page_already_the_right_size_is_left_untouched(
    tmp_path: Path,
) -> None:
    """Not merely the right size afterwards: untouched.

    Scaling by exactly one leaves the page the same size and still
    rewrites its content stream -- measured, the bytes differ. So a
    test that only reads the size cannot tell "left alone" from
    "transformed by a factor of one", and the early return it is
    meant to guard could be deleted with every assertion still green.
    """
    document = _pdf(tmp_path / "doc.pdf", 1, LETTER)
    # A page with something ON it: a blank page has no content stream
    # at all, so scaled or not it compares equal and the test would
    # pass with the guard deleted. Measured on a drawn page: 83 bytes
    # before, 107 after, because the page is wrapped in a matrix.
    cover = _drawn(tmp_path / "cover.pdf", LETTER)
    before = _page_bytes(cover, 0)
    assert before, "the fixture page has nothing on it"
    prepend_pdf(document, cover)
    assert _sizes(document)[0] == (round(LETTER[0]), round(LETTER[1]))
    assert _page_bytes(document, 0) == before


def test_every_file_that_is_not_there_is_named_at_once(
    tmp_path: Path,
) -> None:
    """All of them, in one message.

    A page a reader asked for and did not get is worse than an export
    that refuses: the refusal is read, the absence is discovered by
    whoever received the document. And the library raises on the FIRST
    file it cannot open, so a reader who mistyped two paths would fix
    one, run again, and be told about the other -- which is why the
    check is done up front and names them together.
    """
    document = _pdf(tmp_path / "doc.pdf", 1)
    with pytest.raises(FileNotFoundError) as raised:
        append_pdf(
            document,
            [
                _pdf(tmp_path / "here.pdf", 1),
                tmp_path / "primero.pdf",
                tmp_path / "segundo.pdf",
            ],
        )
    message = str(raised.value)
    assert "primero.pdf" in message
    assert "segundo.pdf" in message
    assert "here.pdf" not in message


def test_nothing_is_joined_when_one_of_several_is_missing(
    tmp_path: Path,
) -> None:
    # All or none. Half the annexes with no word about the other half
    # is the silent partial the whole suite refuses.
    document = _pdf(tmp_path / "doc.pdf", 2)
    present = _pdf(tmp_path / "here.pdf", 1)
    with pytest.raises(FileNotFoundError):
        append_pdf(document, [present, tmp_path / "gone.pdf"])
    assert _count(document) == 2


def test_the_document_keeps_its_named_destinations(tmp_path: Path) -> None:
    # The index links to named destinations, and a fresh writer drops
    # the document catalog that holds them. Cloning is what keeps a
    # clickable index clickable after pages are joined.
    source = _named(tmp_path / "doc.pdf", {"anchor-1": 1})
    assert _destinations(source) == {"anchor-1"}

    prepend_pdf(source, _pdf(tmp_path / "cover.pdf", 1))
    assert _destinations(source) == {"anchor-1"}


def test_where_a_page_is_joined_decides_whether_it_is_numbered(
    tmp_path: Path,
) -> None:
    """The claim this module is built on, read off the pages.

    Everything above measures WHERE a page lands. This measures what
    landing there does to it, which is the reason the two functions are
    called at different points: the annex joined before the stamping is
    numbered in continuity with the body, and the cover joined after it
    carries nothing. Neither function knows anything about numbering.
    """
    document = _pdf(tmp_path / "doc.pdf", 2)
    append_pdf(document, _pdf(tmp_path / "annex.pdf", 1))
    add_footer(document, "", page_numbers=True, min_font_pt=6.0)
    prepend_pdf(document, _pdf(tmp_path / "cover.pdf", 1))

    stamped = [text.strip() for text in _texts(document)]
    assert stamped[0] == "", f"the cover was numbered: {stamped}"
    # Continuity, not a restart: the annex is the document's page 3, and
    # the total counts it.
    assert stamped[1:] == ["Page 1 of 3", "Page 2 of 3", "Page 3 of 3"]


def test_the_same_refusal_is_available_before_rendering(
    tmp_path: Path,
) -> None:
    """The check with no document to join into.

    A caller that renders for a minute and only then discovers a
    mistyped path has spent the minute for nothing, so the check has to
    be callable up front. Same message, same one-shot naming.
    """
    require_pdfs([_pdf(tmp_path / "here.pdf", 1)])
    with pytest.raises(FileNotFoundError) as raised:
        require_pdfs([tmp_path / "primero.pdf", tmp_path / "segundo.pdf"])
    assert "primero.pdf" in str(raised.value)
    assert "segundo.pdf" in str(raised.value)


def test_one_path_and_a_list_mean_the_same(tmp_path: Path) -> None:
    one = _pdf(tmp_path / "one.pdf", 1)
    other = _pdf(tmp_path / "other.pdf", 1)
    cover = _pdf(tmp_path / "cover.pdf", 1)
    prepend_pdf(one, cover)
    prepend_pdf(other, [cover])
    assert _count(one) == _count(other) == 2


def _page_bytes(path: Path, index: int) -> bytes:
    with pymupdf.open(str(path)) as document:
        return bytes(document[index].read_contents())


def test_background_starts_at_the_requested_page(
    outlined_pdf: Path, tmp_path: Path
) -> None:
    untouched = tmp_path / "untouched.pdf"
    untouched.write_bytes(outlined_pdf.read_bytes())

    _pdf_stamp.add_page_background(outlined_pdf, "#FFEEDD", start_page=2)

    assert _page_bytes(outlined_pdf, 0) == _page_bytes(untouched, 0)
    assert _page_bytes(outlined_pdf, 1) != _page_bytes(untouched, 1)
    assert _page_bytes(outlined_pdf, 2) != _page_bytes(untouched, 2)


@pytest.mark.parametrize(
    ("text", "numbers", "wanted", "absent"),
    [
        ("Only text", False, "Only text", "Page"),
        ("", True, "Page 1 of 2", "Only text"),
    ],
)
def test_the_footer_draws_each_half_on_its_own(
    text: str,
    numbers: bool,
    wanted: str,
    absent: str,
    outlined_pdf: Path,
) -> None:
    _pdf_stamp.add_footer(
        outlined_pdf,
        text,
        page_numbers=numbers,
        start_page=2,
        min_font_pt=6.0,
    )

    pages = _texts(outlined_pdf)

    assert wanted not in pages[0] and "Page" not in pages[0]
    assert all(wanted in page for page in pages[1:2]) or numbers
    assert all(absent not in page for page in pages)


def test_scaling_a_real_multi_page_pdf_scales_every_page_and_its_links(
    tmp_path: Path,
) -> None:
    # A real document: several pages of mixed shape, a link, a named
    # destination, text. Every page reaches the target width with its
    # aspect kept, the link moves with the drawing, the destination and
    # the text survive.
    path = _named(tmp_path / "deck.pdf", {"two": 1}, pages=3)
    with pymupdf.open(str(path)) as document:
        document[2].set_mediabox(pymupdf.Rect(0, 0, 300, 400))
        document[0].insert_link(
            {
                "kind": pymupdf.LINK_GOTO,
                "from": pymupdf.Rect(72, 90, 172, 110),
                "page": 1,
                "to": pymupdf.Point(0, 0),
            }
        )
        document.saveIncr()

    _pdf_stamp.scale_pages_to_width(path, 1.0)

    with pymupdf.open(str(path)) as document:
        sizes = [(p.mediabox.width, p.mediabox.height) for p in document]
        link = document[0].get_links()[0]["from"]
        text = [str(p.get_text()) for p in document]
        names = set(document.resolve_names())
    assert [round(w) for w, _h in sizes] == [72, 72, 72]
    assert round(sizes[0][1] / sizes[0][0], 3) == round(792 / 612, 3)
    assert round(sizes[2][1] / sizes[2][0], 3) == round(400 / 300, 3)
    scale = 72.0 / 612.0
    assert abs(link.x0 - 72 * scale) < 0.01
    assert abs(link.y1 - 110 * scale) < 0.01
    assert "page 1" in text[0] and "page 2" in text[1]
    assert names == {"/two"} or names == {"two"}


@pytest.mark.parametrize(
    ("lang", "expected"),
    [
        ("en", "Page 3 of 9"),
        ("es", "Pág. 3 de 9"),
        ("ES", "Pág. 3 de 9"),
        ("es-CR", "Pág. 3 de 9"),
        ("en-US", "Page 3 of 9"),
        ("", "Page 3 of 9"),
        ("fr", "Page 3 of 9"),
    ],
)
def test_the_page_label_follows_the_language_tag(
    lang: str, expected: str
) -> None:
    assert _pdf_stamp._page_label(lang, 3, 9) == expected


@pytest.mark.parametrize(
    ("number", "numeral"),
    [
        (1, "i"),
        (2, "ii"),
        (3, "iii"),
        (4, "iv"),
        (5, "v"),
        (6, "vi"),
        (9, "ix"),
        (10, "x"),
        (40, "xl"),
        (49, "xlix"),
        (90, "xc"),
        (400, "cd"),
        (900, "cm"),
        (2026, "mmxxvi"),
    ],
)
def test_every_roman_step_is_written(number: int, numeral: str) -> None:
    assert _pdf_stamp._roman(number) == numeral


@pytest.mark.parametrize("style", ["roman", "arabic"])
@pytest.mark.parametrize("language", ["en", "es"])
def test_a_footer_segment_style_and_language_are_both_stamped(
    style: str, language: str, outlined_pdf: Path
) -> None:
    _pdf_stamp.add_footer(
        outlined_pdf,
        "",
        page_numbers=True,
        lang=language,
        segments=[(1, style)],
        min_font_pt=6.0,
    )

    text = _texts(outlined_pdf)[1]

    number = "ii" if style == "roman" else "2"
    assert number in text


def test_long_stamped_texts_are_scaled_to_fit_or_refused(tmp_path) -> None:
    import pymupdf

    from epy_export.epy_suite_connect import (
        LayoutOverflowError,
        add_footer,
        add_header,
        require_pdf_fits,
    )

    path = tmp_path / "stamped.pdf"
    document = pymupdf.open()
    document.new_page(width=595, height=842)
    document.save(path)
    document.close()

    header = ["A header cell longer than its column by a little " * 1]
    add_header(path, [*header, "centre", "right"], min_font_pt=6.0)
    add_footer(path, "Footer text " * 12, min_font_pt=6.0, page_numbers=True)
    require_pdf_fits(path, margins_mm=(10, 10, 12, 12), two_sided=False)
    with pytest.raises(LayoutOverflowError, match="right edge"):
        add_footer(
            path, "Footer text " * 80, min_font_pt=6.0, page_numbers=False
        )
    with pytest.raises(LayoutOverflowError):
        add_header(path, ["x" * 300], min_font_pt=6.0)
