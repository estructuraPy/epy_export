"""A long document is cut before level-1 sections and its parts are joined."""

from __future__ import annotations

from pathlib import Path

import fitz
import pytest

from epy_export.epy_suite_connect import (
    join_chunks,
    seed_counters_js,
    split_document,
)

_HEAD = "<html><head><script>var s = '</head>';</script></head><body><main>"


def _section(name: str, extra: str = "", classes: str = "level1") -> str:
    return (
        f'<section id="{name}" class="{classes}">\n<h1>{name}</h1>\n'
        f"<p>{'text ' * 20}</p>{extra}</section>\n"
    )


def _document(*sections: str) -> str:
    return f"{_HEAD}{''.join(sections)}</main></body></html>"


def test_a_short_document_is_one_chunk() -> None:
    document = split_document(
        _document(_section("a"), _section("b")), target_chars=10_000
    )
    assert len(document.chunks) == 1
    html, blanks = document.html(0, 0)
    assert blanks == 0
    assert "epy-part" not in html


def test_sections_are_cut_whole_and_counted() -> None:
    note = '<a href="#fn1" class="footnote-ref">1</a>'
    notes = '<section class="footnotes"><ol><li id="fn1">n</li></ol></section>'
    document = split_document(
        _document(
            "<header>cover</header>",
            _section("a", note),
            _section("b", "<style>.x{}</style>" + '<a href="#a">back</a>'),
            _section("c", note),
            notes,
        ),
        target_chars=50,
    )
    assert [c.notes for c in document.chunks] == [0, 1, 1]
    assert [c.headings for c in document.chunks] == [0, 1, 2]
    assert "cover" in document.chunks[0].body
    assert document.referenced == {"a", "fn1"}
    assert [(lv, ident) for lv, _, ident in document.outline] == [
        (1, "a"),
        (1, "b"),
        (1, "c"),
    ]

    second, blanks = document.html(1, 3)
    assert blanks == 1
    assert "<style>.x{}</style><style>.epy-blank" in second
    assert 'href="https://epy.invalid/a"' in second
    assert "var s = '</head>';" in second
    assert "epy-h1 1;" in second
    assert 'class="footnotes"' not in second
    # The destination is the heading, not the section around it.
    assert '<h1 id="b">' in second

    third, blanks = document.html(2, 4)
    assert blanks == 2
    assert 'class="footnotes"' in third
    assert 'href="#fn1" class="footnote-ref"' in third


def test_a_section_inside_a_block_is_not_a_cut() -> None:
    document = split_document(
        _document(_section("a"), f"<div>{_section('b')}</div>"),
        target_chars=10,
    )
    assert len(document.chunks) == 1


def test_a_document_without_sections_is_one_chunk() -> None:
    document = split_document(_document("<p>plain</p>"), target_chars=1)
    assert [chunk.body for chunk in document.chunks] == ["<p>plain</p>"]


def test_a_page_without_main_is_refused() -> None:
    with pytest.raises(ValueError, match="<main>"):
        split_document("<html><body></body></html>", target_chars=10)


def test_the_counters_of_a_chunk_are_seeded() -> None:
    script = seed_counters_js(7, 90, 3)
    assert "pages 90 page 7 footnote 3 footnote-marker 3" in script


def _part(path: Path, pages: int, *, anchor: str, links: list[str]) -> None:
    with fitz.open() as document:
        for _ in range(pages):
            document.new_page(width=600, height=800)
        for index, target in enumerate(links):
            document[-1].insert_link(
                {
                    "kind": fitz.LINK_URI,
                    "from": fitz.Rect((10, 20 * index, 50, 20 * index + 15)),
                    "uri": target,
                }
            )
        # A named destination, as a browser print writes one.
        catalog = document.pdf_catalog()
        page = document.page_xref(pages - 1)
        dests = document.get_new_xref()
        document.update_object(
            dests, f"<< /{anchor} [{page} 0 R /XYZ 0 700 0] >>"
        )
        document.xref_set_key(catalog, "Dests", f"{dests} 0 R")
        document.save(str(path))


def test_parts_are_joined_with_their_links_and_bookmarks(
    tmp_path: Path,
) -> None:
    first, second = tmp_path / "a.pdf", tmp_path / "b.pdf"
    _part(
        first,
        2,
        anchor="one",
        links=["https://epy.invalid/two", "https://example.org/"],
    )
    _part(
        second,
        3,
        anchor="two",
        links=["https://epy.invalid/one", "https://epy.invalid/nowhere"],
    )
    out = tmp_path / "out.pdf"
    anchors = join_chunks(
        [(first, 0), (second, 2)],
        out,
        [(1, "One", "one"), (3, "Two", "two"), (1, "Gone", "nowhere")],
    )
    assert anchors == {"one": 2, "two": 3}
    with fitz.open(str(out)) as joined:
        assert joined.page_count == 3
        assert joined.get_toc() == [[1, "One", 2], [2, "Two", 3]]
        forward = joined[1].get_links()
        assert [link.get("page") for link in forward] == [2, None]
        assert forward[1]["uri"] == "https://example.org/"
        assert [link["page"] for link in joined[2].get_links()] == [1]


def test_headings_that_are_not_counted_or_cannot_be_bookmarked() -> None:
    unnumbered = (
        '<section id="pre" class="level1 unnumbered">'
        '<h1 class="unnumbered">Preface</h1></section>\n'
    )
    document = split_document(
        _document(unnumbered, "<h2>no id</h2>", _section("a")),
        target_chars=10,
    )
    assert [chunk.headings for chunk in document.chunks] == [0, 0]
    assert [ident for _, _, ident in document.outline] == ["pre", "a"]


def test_a_destination_without_a_page_and_an_empty_outline_are_left_out(
    tmp_path: Path,
) -> None:
    part = tmp_path / "a.pdf"
    _part(part, 1, anchor="one", links=[])
    with fitz.open(part) as document:
        catalog = document.pdf_catalog()
        dests = int(document.xref_get_key(catalog, "Dests")[1].split()[0])
        held = document.xref_object(dests, compressed=True)
        nowhere = held.replace(">>", "/lost[999 0 R/XYZ 0 700 0]>>")
        document.update_object(dests, nowhere)
        document.saveIncr()
    out = tmp_path / "out.pdf"
    assert join_chunks([(part, 0)], out, []) == {"one": 1}
    with fitz.open(out) as joined:
        assert joined.get_toc() == []
