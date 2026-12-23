"""The PPTX writer: each construct lands as the PowerPoint structure."""

from __future__ import annotations

import base64
import zipfile
from pathlib import Path

import pytest
from PIL import Image
from pptx import Presentation
from pptx.oxml.xmlchemy import BaseOxmlElement
from pptx.presentation import Presentation as Deck
from pptx.shapes.autoshape import Shape
from pptx.shapes.graphfrm import GraphicFrame
from pptx.slide import Slide
from pptx.table import Table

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
        shape.text_frame.text
        for shape in slide.shapes
        if isinstance(shape, Shape) and shape.has_text_frame
    ]


def _notes_text(slide: Slide) -> str:
    frame = slide.notes_slide.notes_text_frame
    assert frame is not None
    return frame.text


def _title_text(slide: Slide) -> str:
    title = slide.shapes.title
    assert title is not None
    return title.text


def _text_boxes(slide: Slide) -> list[Shape]:
    return [
        s for s in slide.shapes if isinstance(s, Shape) and s.shape_type == 17
    ]


def _cell_find(table: Table, row: int, col: int, path: str) -> BaseOxmlElement:
    body = table.cell(row, col)._tc.txBody
    assert body is not None
    found = body.find(path)
    assert found is not None
    return found


def _paragraphs(slide: Slide, index: int = 1) -> list:
    shape = [
        s for s in slide.shapes if isinstance(s, Shape) and s.has_text_frame
    ][index]
    return list(shape.text_frame._txBody.findall(f"{A}p"))


def test_the_title_slide_carries_the_front_matter(tmp_path: Path) -> None:
    deck = _make(
        tmp_path,
        "## A\n\nx\n",
        metadata={"title": "T", "subtitle": "S", "author": "Au", "date": "D"},
    )
    first = deck.slides[0]
    assert first.slide_layout.name == "Title Slide"
    assert _shape_text(first) == ["T", "S\nAu", "D"]
    types = [s.placeholder_format.type for s in first.placeholders]
    assert len(types) == 3


def test_a_title_slide_leaves_out_what_the_front_matter_lacks(
    tmp_path: Path,
) -> None:
    deck = _make(tmp_path, "## A\n\nx\n", metadata={"title": "T"})
    assert _shape_text(deck.slides[0]) == ["T"]
    deck = _make(tmp_path, "## A\n\nx\n", metadata={"author": "Au"})
    assert _shape_text(deck.slides[0]) == ["Au"]
    deck = _make(tmp_path, "## A\n\nx\n", metadata={"date": "2026"})
    assert _shape_text(deck.slides[0]) == ["2026"]
    deck = _make(tmp_path, "## A\n\nx\n", metadata={})
    assert deck.slides[0].slide_layout.name == "Title and Content"


def test_a_level_one_heading_is_a_section_header(tmp_path: Path) -> None:
    deck = _make(tmp_path, "# Part\n\n## A\n\nx\n")
    assert deck.slides[0].slide_layout.name == "Section Header"
    assert _shape_text(deck.slides[0]) == ["Part"]
    deck = _make(tmp_path, "# Part\n\nintro\n")
    assert _shape_text(deck.slides[0]) == ["Part", "intro"]


def test_text_before_any_heading_is_a_slide_without_a_title(
    tmp_path: Path,
) -> None:
    deck = _make(tmp_path, "lead text\n")
    assert _shape_text(deck.slides[0]) == ["lead text"]
    assert deck.slides[0].shapes.title is None


def test_speaker_notes_become_the_notes_slide(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\nx\n\n::: notes\nOne\n\nTwo\n:::\n")
    assert _notes_text(deck.slides[0]) == "One\nTwo"
    assert deck.slides[0].has_notes_slide


def test_columns_use_two_content(tmp_path: Path) -> None:
    deck = _make(
        tmp_path,
        "## A\n\nlead\n\n::: columns\n::: column\nleft\n:::\n"
        "::: column\nright\n:::\n::: column\nthird\n:::\n:::\n",
    )
    slide = deck.slides[0]
    assert slide.slide_layout.name == "Two Content"
    assert _shape_text(slide) == ["A", "lead\nleft", "right\nthird"]


def test_a_single_column_is_just_the_body(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n::: columns\n::: column\nonly\n:::\n:::\n")
    assert deck.slides[0].slide_layout.name == "Title and Content"
    assert _shape_text(deck.slides[0]) == ["A", "only"]


def test_a_table_is_a_native_table(tmp_path: Path) -> None:
    deck = _make(
        tmp_path,
        "## A\n\n| a | b | c |\n|:--|:-:|--:|\n| 1 | **2** | $y$ |\n",
    )
    shapes = list(deck.slides[0].shapes)
    table = next(
        s for s in shapes if isinstance(s, GraphicFrame) and s.has_table
    ).table
    assert len(table.rows) == 2 and len(table.columns) == 3
    assert table.cell(0, 0).text == "a"
    assert table.cell(1, 1).text == "2"
    assert table.first_row is True
    assert _cell_find(table, 1, 2, f"{A}p/{A}pPr").get("algn") == "r"
    assert _cell_find(table, 1, 1, f"{A}p/{A}pPr").get("algn") == "ctr"
    body = table.cell(1, 0)._tc.txBody
    assert body is not None
    assert body.find(f"{A}p/{A}pPr") is None
    assert len(deck.slides[0].placeholders) == 1


def test_text_and_a_table_share_the_body_frame(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\nlead\n\n| a |\n|---|\n| 1 |\n")
    slide = deck.slides[0]
    holder = slide.placeholders[1]
    table = next(s for s in slide.shapes if s.has_table)
    assert holder.top + holder.height <= table.top
    assert table.top > holder.top


def test_pictures_fit_the_frame_with_their_caption(tmp_path: Path) -> None:
    _png(tmp_path)
    deck = _make(tmp_path, "## A\n\n![The *cap*](a.png)\n", base_dir=tmp_path)
    slide = deck.slides[0]
    picture = next(s for s in slide.shapes if s.shape_type == 13)
    layout = deck.slide_layouts.get_by_name("Title and Content")
    assert layout is not None
    frame = layout.placeholders[1]
    assert picture.width <= frame.width and picture.height <= frame.height
    assert picture.width * 2 == pytest.approx(picture.height, abs=2)
    caption = _text_boxes(slide)
    assert caption[0].text_frame.text == "The cap"
    assert len(slide.placeholders) == 1


def test_a_data_uri_picture_without_a_caption(tmp_path: Path) -> None:
    data = base64.b64encode(_png(tmp_path).read_bytes()).decode("ascii")
    deck = _make(tmp_path, f"## A\n\n![](data:image/png;base64,{data})\n")
    shapes = list(deck.slides[0].shapes)
    assert sum(1 for s in shapes if s.shape_type == 13) == 1
    assert not [s for s in shapes if s.shape_type == 17]


def test_text_and_two_pictures_split_the_frame(tmp_path: Path) -> None:
    _png(tmp_path, "a.png")
    _png(tmp_path, "b.png")
    deck = _make(
        tmp_path,
        "## A\n\nlead text with ![x](a.png) and ![y](b.png)\n",
        base_dir=tmp_path,
    )
    slide = deck.slides[0]
    pictures = [s for s in slide.shapes if s.shape_type == 13]
    assert len(pictures) == 2
    assert pictures[0].top < pictures[1].top
    holder = slide.placeholders[1]
    assert holder.top + holder.height <= pictures[0].top
    assert _shape_text(slide)[1] == "lead text with  and "


def test_a_missing_image_is_an_italic_placeholder(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\n![alt text](gone.png)\n\n![](gone.png)\n")
    boxes = _text_boxes(deck.slides[0])
    assert [b.text_frame.text for b in boxes] == ["[alt text]", ""]
    run = boxes[0].text_frame._txBody.find(f"{A}p/{A}r/{A}rPr")
    assert run.get("i") == "1"


def test_an_image_format_powerpoint_cannot_embed_is_a_named_error(
    tmp_path: Path,
) -> None:
    (tmp_path / "v.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="v.svg"):
        _make(tmp_path, "## A\n\n![](v.svg)\n", base_dir=tmp_path)


def test_footnotes_go_to_a_last_slide(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\nx[^1]\n\n[^1]: first\n\n[^2]: second\n")
    last = deck.slides[len(deck.slides) - 1]
    assert _title_text(last) == "Notes"
    assert _shape_text(last)[1] == "1. first"
    body = _paragraphs(deck.slides[0])[0]
    sup = body.findall(f"{A}r")[-1].find(f"{A}rPr")
    assert sup.get("baseline") == "30000"


def test_a_language_without_terms_writes_english(tmp_path: Path) -> None:
    deck = _make(tmp_path, "## A\n\nx[^1]\n\n[^1]: f\n", lang="xx")
    assert _title_text(deck.slides[1]) == "Notes"
    run = _paragraphs(deck.slides[0])[0].find(f"{A}r/{A}rPr")
    assert run.get("lang") == "en-US"
    deck = _make(tmp_path, "## A\n\nx\n", lang="es")
    run = _paragraphs(deck.slides[0])[0].find(f"{A}r/{A}rPr")
    assert run.get("lang") == "es-ES"


def test_citations_and_the_bibliography(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@book{k, author={Doe, Jane}, title={T}, year={2020},"
        " publisher={P}}\n",
        encoding="utf-8",
    )
    deck = _make(
        tmp_path,
        "## A\n\nsee [@k, p. 3] and @k\n\n## R\n\n::: {#refs}\n:::\n",
        citations=citation_setup(bib, "apa", "en"),
    )
    texts = _shape_text(deck.slides[0])
    assert "Doe" in texts[1]
    refs = _shape_text(deck.slides[1])[1]
    assert "Doe" in refs and "2020" in refs


def test_a_reference_deck_without_a_layout_is_a_named_error(
    tmp_path: Path,
) -> None:
    reference = tmp_path / "ref.pptx"
    Presentation().save(str(reference))
    with zipfile.ZipFile(reference) as package:
        entries = [(n, package.read(n)) for n in package.namelist()]
    renamed = tmp_path / "renamed.pptx"
    with zipfile.ZipFile(renamed, "w") as out:
        for name, data in entries:
            out.writestr(
                name,
                data.replace(b'name="Section Header"', b'name="Sec"'),
            )
    with pytest.raises(ValueError, match="Section Header"):
        _make(tmp_path, "# Part\n", reference_doc=renamed)


def test_notes_flatten_citations_and_soft_breaks(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@book{k, author={Doe, Jane}, title={T}, year={2020},"
        " publisher={P}}\n",
        encoding="utf-8",
    )
    deck = _make(
        tmp_path,
        "## A\n\nx\n\n::: notes\nsee [@k] and\nnext line `c` $m$ end\\\n"
        "hard\n:::\n",
        citations=citation_setup(bib, "ieee", "en"),
    )
    notes = _notes_text(deck.slides[0])
    assert notes == "see [1] and next line c m end hard"


def test_a_layout_without_a_title_is_a_named_error(tmp_path: Path) -> None:
    deck = Presentation()
    layout = deck.slide_layouts.get_by_name("Title and Content")
    assert layout is not None
    title = layout.placeholders.get(0)
    assert title is not None
    title._element.getparent().remove(title._element)
    reference = tmp_path / "ref.pptx"
    deck.save(str(reference))
    with pytest.raises(ValueError, match="no title placeholder"):
        _make(tmp_path, "## A\n\nx\n", reference_doc=reference)
