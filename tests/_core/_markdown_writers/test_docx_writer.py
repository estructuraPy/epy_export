"""The DOCX writer: each construct lands as the Word structure."""

from __future__ import annotations

import base64
import zipfile
from pathlib import Path

import pytest
from docx import Document
from docx.document import Document as DocxDocument
from docx.shared import Emu
from docx.styles.style import CharacterStyle
from PIL import Image

from epy_export._core._markdown_writers._docx import markdown_to_docx
from epy_export._core._markdown_writers._docx_writer import (
    DocxWriter,
    ensure_style,
)
from epy_export._core._markdown_writers._html_reader import (
    citation_setup,
    parse_markdown,
)


def _make(
    tmp_path: Path, source: str, **kwargs: object
) -> tuple[DocxDocument, str]:
    target = tmp_path / "out.docx"
    markdown_to_docx(source, target, **kwargs)  # type: ignore[arg-type]
    with zipfile.ZipFile(target) as package:
        body = package.read("word/document.xml").decode("utf-8")
    return Document(str(target)), body


def _png(tmp_path: Path, name: str = "a.png", size: int = 40) -> Path:
    path = tmp_path / name
    Image.new("RGB", (size, size), "red").save(path)
    return path


def _texts(document: DocxDocument) -> list[str]:
    return [p.text for p in document.paragraphs]


def test_headings_paragraphs_and_title_block(tmp_path: Path) -> None:
    document, body = _make(
        tmp_path,
        "# Intro {#sec-intro}\n\nFirst para.\n\nSecond *em* **bo** ~~st~~"
        " H~2~O x^2^ `code` line\\\nbreak and  soft\nbreak.\n\n"
        "---\n\n> quote\n",
        metadata={"title": "T", "subtitle": "S", "author": "A", "date": "D"},
    )
    styles = [p.style.name for p in document.paragraphs if p.style]
    assert styles[:4] == ["Title", "Subtitle", "Author", "Date"]
    assert "Heading 1" in styles
    assert "First Paragraph" in styles
    assert "Body Text" in styles
    assert "Block Text" in styles
    assert 'w:name="sec_intro"' in body
    assert "<w:strike/>" in body
    assert "<w:br/>" in body
    assert document.core_properties.title == "T"
    assert document.core_properties.author == "A"


def test_metadata_may_be_empty(tmp_path: Path) -> None:
    document, _ = _make(tmp_path, "plain\n")
    assert _texts(document) == ["plain"]


def test_lists_use_literal_markers(tmp_path: Path) -> None:
    document, _ = _make(
        tmp_path,
        "- a\n- b\n  1. x\n  2. y\n\n3. c\n4. d\n\n- [ ] open\n- [x] done\n",
    )
    texts = _texts(document)
    assert any(t.endswith("a") and t.startswith("\u2022") for t in texts)
    assert any(t.startswith("1.") for t in texts)
    assert any(t.startswith("3.") for t in texts)
    assert sum("\u2610" in t for t in texts) == 1
    assert sum("\u2611" in t for t in texts) == 1


def test_loose_list_items_keep_one_marker(tmp_path: Path) -> None:
    document, _ = _make(tmp_path, "- first\n\n  second para\n\n- next\n")
    texts = _texts(document)
    assert sum(t.startswith("\u2022") for t in texts) == 2
    assert "second para" in texts


def test_code_blocks_get_colours_and_unknown_languages_stay_plain(
    tmp_path: Path,
) -> None:
    document, body = _make(
        tmp_path,
        "```python\ndef f():\n    return 1\n```\n\n"
        "```{.python}\nx = 1\n```\n\n"
        "```nosuchlang\nraw\n```\n\n```\nplain\n\nmore\n```\n\n"
        "```{=html}\n<b>raw</b>\n```\n\n    indented\n",
    )
    assert "Source Code" in {
        p.style.name for p in document.paragraphs if p.style is not None
    }
    assert "<w:color w:val=" in body
    assert "<b>raw</b>" not in body


def test_hr_and_page_break(tmp_path: Path) -> None:
    _, body = _make(
        tmp_path,
        'a\n\n---\n\n<div class="page-break"></div>\n\n'
        '<div class="other"></div>\n\nb\n',
    )
    assert "<w:pBdr>" in body
    assert 'w:type="page"' in body


def test_definition_lists(tmp_path: Path) -> None:
    document, _ = _make(tmp_path, "Term\n: Meaning one\n\nOther\n: Two\n")
    names = [p.style.name for p in document.paragraphs if p.style]
    assert names.count("Definition Term") == 2
    assert "Meaning one" in _texts(document)


def test_callouts_and_plain_divs(tmp_path: Path) -> None:
    document, body = _make(
        tmp_path,
        "::: callout-note\ninside note\n:::\n\n"
        "::: {.callout-warning}\nwarn\n:::\n\n"
        "::: callout-title\nTitle\n:::\n\n"
        "::: callout-unknown\nplain\n:::\n\n::: box\nboxed\n:::\n",
    )
    assert len(document.tables) == 2
    assert "w:tcBorders" in body
    assert "boxed" in _texts(document)


def test_tables_with_header_alignment_and_caption(tmp_path: Path) -> None:
    document, body = _make(
        tmp_path,
        "| a | b | c |\n|:--|--:|:-:|\n| 1 | 2 | 3 |\n\n: Caption here\n\n"
        "+------+------+\n| g    | h    |\n+======+======+\n| 1    | 2    |\n"
        "+------+------+\n\nafter\n",
    )
    assert len(document.tables) == 2
    assert "<w:tblHeader/>" in body
    assert 'w:jc w:val="right"' in body
    assert 'w:jc w:val="center"' in body
    assert "Caption here" in _texts(document)


def test_a_headerless_grid_table(tmp_path: Path) -> None:
    document, body = _make(
        tmp_path, "+---+---+\n| a | b |\n+---+---+\n| c | d |\n+---+---+\n"
    )
    assert len(document.tables) == 1
    assert "<w:tblHeader/>" not in body


def test_hyperlinks_and_anchors(tmp_path: Path) -> None:
    document, body = _make(
        tmp_path,
        "# Target {#tgt}\n\n[ext](http://example.org) and [int](#tgt) "
        "and [span]{#sp} and <http://auto.org>.\n",
    )
    assert body.count("<w:hyperlink") >= 3
    assert 'w:anchor="tgt"' in body
    assert 'w:name="sp"' in body


def test_duplicate_and_odd_bookmark_names(tmp_path: Path) -> None:
    _, body = _make(
        tmp_path,
        "[a]{#9x} [b]{#9x} [c]{#a-b} [d]{#a.b}\n",
    )
    assert body.count("<w:bookmarkStart") == 3


def test_inline_math_and_display_math(tmp_path: Path) -> None:
    _, body = _make(tmp_path, "Inline $x^2$ and\n\n$$\\frac{a}{b}$$\n")
    assert "<m:oMath>" in body or "<m:oMath " in body
    assert "<m:oMathPara" in body


def test_footnotes_become_a_part(tmp_path: Path) -> None:
    target = tmp_path / "n.docx"
    markdown_to_docx(
        "A[^1] and B[^2].\n\n[^1]: First note.\n[^2]: Second\n\n    para.\n",
        target,
    )
    with zipfile.ZipFile(target) as package:
        notes = package.read("word/footnotes.xml").decode("utf-8")
        body = package.read("word/document.xml").decode("utf-8")
    assert "First note." in notes
    assert "<w:footnoteRef/>" in notes
    assert "continuationSeparator" in notes
    assert body.count("<w:footnoteReference") == 2


def test_documents_without_notes_have_no_part(tmp_path: Path) -> None:
    target = tmp_path / "n.docx"
    markdown_to_docx("plain\n", target)
    with zipfile.ZipFile(target) as package:
        assert "word/footnotes.xml" not in package.namelist()


def test_images_files_data_uris_and_figures(tmp_path: Path) -> None:
    png = _png(tmp_path)
    big = _png(tmp_path, "big.png", size=4000)
    data = base64.b64encode(png.read_bytes()).decode("ascii")
    document, body = _make(
        tmp_path,
        f"![Fig cap](a.png){{#fig-a width=50%}}\n\n"
        f"Inline ![alt](a.png){{width=2cm}} x ![alt](a.png){{width=10mm}}"
        f" ![alt](a.png){{width=1in}} ![alt](a.png){{width=20pt}}"
        f" ![alt](a.png){{width=30}} ![alt](a.png){{width=weird}}"
        f" ![d](data:image/png;base64,{data}) ![](a.png)\n\n"
        "![huge](big.png)\n\n![missing](nope.png) ![](nope.png) "
        "![remote](http://x.org/a.png)\n",
        base_dir=tmp_path,
    )
    assert len(document.inline_shapes) >= 9
    assert "Fig cap" in _texts(document)
    assert "[missing]" in "".join(_texts(document))
    assert big.is_file()
    assert 'w:name="fig_a"' in body


def test_wide_images_are_scaled_to_the_page(tmp_path: Path) -> None:
    _png(tmp_path, "big.png", size=4000)
    document, _ = _make(tmp_path, "![x](big.png)\n", base_dir=tmp_path)
    width = document.inline_shapes[0].width
    section = document.sections[0]
    limit = (
        int(section.page_width or 0)
        - int(section.left_margin or 0)
        - int(section.right_margin or 0)
    )
    assert int(width) <= limit


def test_absolute_image_paths_ignore_the_base_dir(tmp_path: Path) -> None:
    png = _png(tmp_path)
    document, _ = _make(tmp_path, f"![x]({png.as_posix()})\n")
    assert len(document.inline_shapes) == 1


def test_an_image_that_word_cannot_embed_is_an_error(tmp_path: Path) -> None:
    (tmp_path / "v.svg").write_text(
        "<svg xmlns='http://www.w3.org/2000/svg'/>", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="v.svg"):
        markdown_to_docx(
            "![x](v.svg)\n", tmp_path / "o.docx", base_dir=tmp_path
        )


def test_citations_and_bibliography(tmp_path: Path) -> None:
    bib = tmp_path / "refs.bib"
    bib.write_text(
        "@article{k1, author={Doe, Jane}, title={Some Title}, "
        "journal={J}, year={2020}}\n"
        "@book{k2, author={Roe, Rick}, title={Book}, publisher={P}, "
        "year={2019}}\n",
        encoding="utf-8",
    )
    setup = citation_setup(bib, "ieee", "en")
    document, _ = _make(
        tmp_path,
        "See [@k1; @k2, p. 3] and @k2.\n\n::: {#refs}\n:::\n",
        citations=setup,
    )
    text = "\n".join(_texts(document))
    assert "[1]" in text
    assert "Some title" in text
    assert "Bibliography" in {
        p.style.name for p in document.paragraphs if p.style
    }


def test_citations_without_a_bibliography_stay_as_text(
    tmp_path: Path,
) -> None:
    document, _ = _make(tmp_path, "See [@k1] now.\n")
    assert "@k1" in "\n".join(_texts(document))


def test_ensure_style_creates_every_kind_once() -> None:
    document = Document()
    for name in (
        "Body Text",
        "First Paragraph",
        "Compact",
        "Block Text",
        "Source Code",
        "Verbatim Char",
        "Footnote Reference",
        "Hyperlink",
        "Table",
        "Image Caption",
        "Brand New Style",
    ):
        assert ensure_style(document, name) == name
        assert ensure_style(document, name) == name
    style = document.styles["Source Code"]
    assert isinstance(style, CharacterStyle)  # a paragraph style is one too
    assert style.font.name


def test_a_reference_document_supplies_its_styles(tmp_path: Path) -> None:
    reference = tmp_path / "ref.docx"
    seed = Document()
    seed.add_paragraph("sample content that must go")
    seed.save(str(reference))
    document, _ = _make(tmp_path, "new\n", reference_doc=reference)
    assert _texts(document) == ["new"]


def test_writer_exposes_the_page_content_width() -> None:
    document = Document()
    writer = DocxWriter(document, parse_markdown("x\n"), None)
    assert isinstance(writer.content_width, Emu)
    assert int(writer.content_width) > 0


def test_unknown_tokens_are_skipped_and_html_inline_br(tmp_path: Path) -> None:
    document, body = _make(
        tmp_path, "a<br>b <span>raw</span> <!-- c -->\n\n<div>x</div>\n"
    )
    assert "<w:br/>" in body
    assert document.paragraphs


def test_a_callout_with_several_paragraphs_fills_its_cell(
    tmp_path: Path,
) -> None:
    document, _ = _make(tmp_path, "::: callout-tip\nfirst\n\nsecond\n:::\n")
    cell = document.tables[0].cell(0, 0)
    assert [p.text for p in cell.paragraphs] == ["first", "second"]


def test_author_year_bibliographies_have_no_label(tmp_path: Path) -> None:
    bib = tmp_path / "refs.bib"
    bib.write_text(
        "@article{k1, author={Doe, Jane}, title={T}, journal={J}, "
        "year={2020}}\n",
        encoding="utf-8",
    )
    document, _ = _make(
        tmp_path,
        "See [@k1].\n\n::: {#refs}\n:::\n",
        citations=citation_setup(bib, "apa", "en"),
    )
    assert any("Doe" in t and not t.startswith("[") for t in _texts(document))


def test_an_empty_footnote_is_still_written(tmp_path: Path) -> None:
    target = tmp_path / "e.docx"
    markdown_to_docx("A[^1].\n\n[^1]:\n", target)
    assert target.is_file()


def test_raw_inline_code_is_dropped(tmp_path: Path) -> None:
    document, _ = _make(tmp_path, "a `<b>`{=html} c\n")
    assert "<b>" not in "".join(_texts(document))
