"""The text of a slide: blocks and inlines as DrawingML paragraphs."""

from __future__ import annotations

import zipfile
from pathlib import Path
from typing import Any, cast

from PIL import Image
from pptx import Presentation
from pptx.presentation import Presentation as Deck
from pptx.slide import Slide

from epy_export._core._markdown_writers._html_reader import citation_setup
from epy_export._core._markdown_writers._pptx import markdown_to_pptx

A = "{http://schemas.openxmlformats.org/drawingml/2006/main}"


def _png(tmp_path: Path, name: str = "a.png", size: int = 40) -> Path:
    path = tmp_path / name
    Image.new("RGB", (size, size * 2), "red").save(path)
    return path


def _make(tmp_path: Path, source: str, **kwargs: object) -> Deck:
    target = tmp_path / "out.pptx"
    markdown_to_pptx(source, target, **kwargs)  # type: ignore[arg-type]
    return Presentation(str(target))


def _shape_text(slide: Slide) -> list[str]:
    return [
        cast(Any, shape).text_frame.text
        for shape in slide.shapes
        if shape.has_text_frame
    ]


def _paragraphs(slide: Slide, index: int = 1) -> list:
    shape = [s for s in slide.shapes if s.has_text_frame][index]
    return list(cast(Any, shape).text_frame._txBody.findall(f"{A}p"))


def test_paragraphs_have_no_bullet_and_items_have_one(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\npara\n\n- x\n  - deep\n\n1. one\n2. two\n")
    paras = _paragraphs(deck.slides[0])
    assert paras[0].find(f"{A}pPr/{A}buNone") is not None
    assert paras[1].find(f"{A}pPr").get("lvl") == "0"
    assert paras[1].find(f"{A}pPr/{A}buNone") is None
    assert paras[2].find(f"{A}pPr").get("lvl") == "1"
    ordered = paras[3].find(f"{A}pPr")
    assert ordered.find(f"{A}buAutoNum").get("type") == "arabicPeriod"
    assert ordered.find(f"{A}buAutoNum").get("startAt") is None


def test_an_ordered_list_keeps_its_start(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n3. three\n4. four\n")
    paras = _paragraphs(deck.slides[0])
    assert paras[0].find(f"{A}pPr/{A}buAutoNum").get("startAt") == "3"
    assert paras[1].find(f"{A}pPr/{A}buAutoNum").get("startAt") == "4"


def test_task_items_carry_their_box(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n- [x] done\n- [ ] open\n- plain\n")
    body = cast(Any, deck.slides[0].shapes[1])
    texts = [p.text for p in body.text_frame.paragraphs]
    assert texts == ["☑ done", "☐ open", "plain"]


def test_a_second_paragraph_of_an_item_is_indented_unmarked(
    tmp_path: Path,
) -> None:
    deck = _make(tmp_path, "## A\n\n- first\n\n  more\n")
    paras = _paragraphs(deck.slides[0])
    assert paras[0].find(f"{A}pPr/{A}buNone") is None
    assert paras[1].find(f"{A}pPr/{A}buNone") is not None
    assert int(paras[1].find(f"{A}pPr").get("marL")) > 0


def test_inline_formatting_lands_on_the_runs(tmp_path: Path) -> None:
    deck = _make(
        tmp_path,
        "## A\n\n*i* **b** ~~s~~ H~2~O x^2^ `code` [l](https://e.org)"
        " [in](#x)\\\nline <br> end\n",
    )
    runs = _paragraphs(deck.slides[0])[0].findall(f"{A}r")
    by_text = {r.find(f"{A}t").text: r.find(f"{A}rPr") for r in runs}
    assert by_text["i"].get("i") == "1"
    assert by_text["b"].get("b") == "1"
    assert by_text["s"].get("strike") == "sngStrike"
    assert by_text["2"].get("baseline") in {"-25000", "30000"}
    assert by_text["code"].find(f"{A}latin").get("typeface") == "Consolas"
    assert by_text["l"].find(f"{A}hlinkClick") is not None
    assert by_text["in"].find(f"{A}hlinkClick") is None
    assert len(_paragraphs(deck.slides[0])[0].findall(f"{A}br")) == 2
    rels = deck.slides[0].part.rels.values()
    assert any(r.is_external and r.target_ref == "https://e.org" for r in rels)


def test_nested_formats_restore_after_their_close(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n**bold *both* bold** plain\n")
    runs = _paragraphs(deck.slides[0])[0].findall(f"{A}r")
    flags = [
        (r.find(f"{A}rPr").get("b"), r.find(f"{A}rPr").get("i")) for r in runs
    ]
    assert flags == [("1", None), ("1", "1"), ("1", None), (None, None)]


def test_math_is_native_office_math(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\nInline $x^2$ and\n\n$$\\frac{a}{b}$$\n")
    target = tmp_path / "out.pptx"
    with zipfile.ZipFile(target) as package:
        xml = package.read("ppt/slides/slide1.xml").decode("utf-8")
    assert xml.count("<a14:m ") == 2
    assert "<m:oMathPara" in xml and "<m:oMath" in xml
    assert len(deck.slides) == 1


def test_a_blockquote_is_indented(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n> quoted\n>\n> > deeper\n")
    paras = _paragraphs(deck.slides[0])
    assert int(paras[0].find(f"{A}pPr").get("marL")) == 457200
    assert int(paras[1].find(f"{A}pPr").get("marL")) == 914400


def test_code_is_monospace_per_line_and_raw_blocks_are_dropped(
    tmp_path: Path,
) -> None:
    deck = _make(
        tmp_path,
        "## A\n\n```python\nx = 1\n\ny = 2\n```\n\n"
        "```{=html}\n<b>no</b>\n```\n",
    )
    paras = _paragraphs(deck.slides[0])
    assert len(paras) == 3
    run = paras[0].find(f"{A}r/{A}rPr")
    assert run.get("sz") == "1400"
    assert run.find(f"{A}latin").get("typeface") == "Consolas"
    assert paras[1].find(f"{A}r") is None


def test_a_heading_inside_a_slide_is_a_bold_line(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n### Sub\n\ntext\n")
    paras = _paragraphs(deck.slides[0])
    assert paras[0].find(f"{A}r/{A}rPr").get("b") == "1"


def test_definitions_have_a_bold_term_and_an_indented_body(
    tmp_path: Path,
) -> None:
    deck = _make(tmp_path, "## A\n\nTerm\n:   Definition text\n")
    paras = _paragraphs(deck.slides[0])
    assert paras[0].find(f"{A}r/{A}rPr").get("b") == "1"
    assert int(paras[1].find(f"{A}pPr").get("marL")) == 342900


def test_ignored_blocks_leave_no_paragraph(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n---\n\n<div>raw</div>\n\ntext\n")
    assert _shape_text(deck.slides[0]) == ["A", "text"]


def test_numeric_bibliography_rows_carry_their_label(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@book{k, author={Doe, Jane}, title={T}, year={2020},"
        " publisher={P}}\n",
        encoding="utf-8",
    )
    deck = _make(
        tmp_path,
        "## A\n\n[@k]\n\n## R\n\n::: {#refs}\n:::\n",
        citations=citation_setup(bib, "ieee", "en"),
    )
    assert _shape_text(deck.slides[1])[1].startswith("[1] ")


def test_a_superscript_citation_style_raises_the_marker(
    tmp_path: Path,
) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@book{k, author={Doe, Jane}, title={T}, year={2020},"
        " publisher={P}}\n",
        encoding="utf-8",
    )
    deck = _make(
        tmp_path,
        "## A\n\nsee [@k]\n",
        citations=citation_setup(bib, "nature", "en"),
    )
    runs = _paragraphs(deck.slides[0])[0].findall(f"{A}r")
    assert any(r.find(f"{A}rPr").get("baseline") == "30000" for r in runs)


def test_raw_inline_code_and_other_inline_html_are_dropped(
    tmp_path: Path,
) -> None:
    deck = _make(tmp_path, "## A\n\nfoo `<b>`{=html} <span>bar</span> baz\n")
    assert _shape_text(deck.slides[0])[1] == "foo  bar baz"


def test_a_citation_without_a_bibliography_stays_as_written(
    tmp_path: Path,
) -> None:
    deck = _make(tmp_path, "## A\n\nsee [@k] here\nsecond line\n")
    assert _shape_text(deck.slides[0])[1] == "see [@k] here second line"


def test_a_div_inside_a_quote_is_read_through(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n> ::: card\n> inside\n> :::\n")
    assert _shape_text(deck.slides[0])[1] == "inside"
