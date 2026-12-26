"""The door's in-process Markdown functions."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from docx import Document

from epy_export.epy_suite_connect import (
    BibtexError,
    CitationStyleError,
    MarkdownEngineError,
    citation_style_names,
    keep_docx_rows_whole,
    latex_support_preamble,
    markdown_to_docx,
    markdown_to_html,
    markdown_to_latex,
)

BIB = (
    "@article{k1, author={Doe, Jane}, title={Some Title}, journal={J}, "
    "year={2020}}\n"
)


def test_styles_are_listed() -> None:
    names = citation_style_names()
    assert "ieee" in names
    assert "apa" in names


def test_html_with_citations(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(BIB, encoding="utf-8")
    html = markdown_to_html(
        "# Head\n\nSee [@k1].\n", bibliography=bib, csl="ieee", lang="en"
    )
    assert "<section" in html
    assert 'class="citation"' in html
    assert 'id="refs"' in html


def test_html_without_citations_or_sections() -> None:
    html = markdown_to_html("# Head\n\ntext\n", section_divs=False)
    assert "<section" not in html
    assert "<h1" in html


def test_docx_round_trip(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(BIB, encoding="utf-8")
    target = tmp_path / "o.docx"
    markdown_to_docx(
        "See [@k1].\n",
        target,
        bibliography=bib,
        csl="apa",
        metadata={"title": "T"},
    )
    assert "T" in [p.text for p in Document(str(target)).paragraphs]


def test_errors_are_named(tmp_path: Path) -> None:
    broken = tmp_path / "broken.bib"
    broken.write_text("@article{k, title={unbalanced", encoding="utf-8")
    with pytest.raises(BibtexError):
        markdown_to_html("x\n", bibliography=broken)
    bib = tmp_path / "r.bib"
    bib.write_text(BIB, encoding="utf-8")
    with pytest.raises(CitationStyleError):
        markdown_to_html("x\n", bibliography=bib, csl="no-such-style")


def test_a_missing_extra_is_a_named_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(
        sys.modules, "epy_export._core._markdown_writers._html_reader", None
    )
    monkeypatch.setitem(
        sys.modules, "epy_export._core._markdown_writers._docx", None
    )
    monkeypatch.setitem(
        sys.modules, "epy_export._core._markdown_writers._latex", None
    )
    with pytest.raises(MarkdownEngineError, match="markdown"):
        markdown_to_html("x\n")
    with pytest.raises(MarkdownEngineError, match="markdown"):
        markdown_to_docx("x\n", tmp_path / "o.docx")
    with pytest.raises(MarkdownEngineError, match="markdown"):
        keep_docx_rows_whole(tmp_path / "o.docx")
    with pytest.raises(MarkdownEngineError, match="markdown"):
        markdown_to_latex("x\n")
    with pytest.raises(MarkdownEngineError, match="markdown"):
        latex_support_preamble()


def test_html_numbers_sections_on_request() -> None:
    html = markdown_to_html(
        "# Head\n", section_divs=False, number_sections=True
    )
    assert 'class="header-section-number">1</span>' in html


def test_latex_body_with_citations(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(BIB, encoding="utf-8")
    body = markdown_to_latex(
        "# Head\n\nSee [@k1].\n",
        bibliography=bib,
        csl="ieee",
        base_dir=tmp_path,
    )
    assert "\\section{Head}" in body
    assert "See [1]." in body
    assert "\\begin{epyreferences}" in body
    assert "epyreferences" in latex_support_preamble()


def test_the_door_keeps_the_rows_of_a_written_document(
    tmp_path: Path,
) -> None:
    target = tmp_path / "o.docx"
    document = Document()
    document.add_table(rows=1, cols=1)
    document.save(str(target))
    keep_docx_rows_whole(target)
    xml = Document(str(target)).element.body.xml
    assert xml.count("w:cantSplit") == 1
