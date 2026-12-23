"""A Markdown document cut into slides."""

from __future__ import annotations

from epy_export._core._markdown_writers._html_reader import parse_markdown
from epy_export._core._markdown_writers._pptx_model import split_slides


def _split(source: str, level: int = 2):
    return split_slides(parse_markdown(source), level)


def test_headings_start_slides_and_blocks_follow_them() -> None:
    slides, notes = _split("# Part\n\n## A\n\none\n\n- x\n\n## B\n")
    assert [s.level for s in slides] == [1, 2, 2]
    assert [s.title.content for s in slides if s.title] == ["Part", "A", "B"]
    assert [t.type for t in slides[1].blocks][:3] == [
        "paragraph_open",
        "inline",
        "paragraph_close",
    ]
    assert notes == {}


def test_content_before_a_heading_is_a_slide_without_a_title() -> None:
    slides, _ = _split("lead\n\n## A\n")
    assert slides[0].title is None and slides[0].level == 0
    assert slides[1].title is not None


def test_an_empty_document_has_no_slide() -> None:
    assert _split("")[0] == []


def test_a_deeper_heading_is_a_block_of_its_slide() -> None:
    slides, _ = _split("## A\n\n### Sub\n\ntext\n")
    assert len(slides) == 1
    assert slides[0].blocks[0].type == "heading_open"


def test_notes_are_plain_paragraphs() -> None:
    slides, _ = _split(
        "## A\n\nbody\n\n::: notes\nSay *this*\n\nand `that`\n:::\n"
    )
    assert slides[0].notes == ["Say this", "and that"]
    assert all(t.type != "div_open" for t in slides[0].blocks)


def test_columns_are_collected_in_order() -> None:
    slides, _ = _split(
        "## A\n\nlead\n\n::: columns\n::: column\nleft\n:::\n"
        "::: column\nright\n:::\n:::\n"
    )
    assert len(slides[0].columns) == 2
    assert slides[0].columns[0][1].content == "left"
    assert slides[0].columns[1][1].content == "right"


def test_other_divs_are_flattened() -> None:
    slides, _ = _split("## A\n\n::: card\ninside\n:::\n")
    assert [t.type for t in slides[0].blocks] == [
        "paragraph_open",
        "inline",
        "paragraph_close",
    ]


def test_pauses_are_dropped() -> None:
    slides, _ = _split("## A\n\none\n\n. . .\n\ntwo\n")
    contents = [t.content for t in slides[0].blocks if t.type == "inline"]
    assert contents == ["one", "two"]


def test_footnotes_are_numbered_and_kept_out_of_the_flow() -> None:
    slides, notes = _split(
        "## A\n\nx[^a] y[^b]\n\n[^a]: first\n\n[^b]: second\n"
    )
    assert sorted(notes) == [1, 2]
    assert [t.content for t in notes[1] if t.type == "inline"] == ["first"]
    assert all(t.type != "footnote_block_open" for t in slides[0].blocks)


def test_columns_ignore_what_is_not_a_column() -> None:
    slides, _ = _split(
        "## A\n\n::: columns\nstray\n\n::: aside\nnot a column\n:::\n"
        "::: column\nleft\n:::\n:::\n"
    )
    assert len(slides[0].columns) == 1
    assert slides[0].columns[0][1].content == "left"
