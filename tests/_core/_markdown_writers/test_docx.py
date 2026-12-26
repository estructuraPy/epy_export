"""The public DOCX entry point."""

from __future__ import annotations

from pathlib import Path

from docx import Document
from docx.oxml.ns import qn

from epy_export._core._markdown_writers._docx import (
    keep_docx_rows_whole,
    markdown_to_docx,
)


def test_a_reference_body_is_replaced_and_its_section_kept(
    tmp_path: Path,
) -> None:
    reference = tmp_path / "ref.docx"
    seed = Document()
    seed.add_paragraph("sample")
    seed.sections[0].left_margin = 914400 * 2
    seed.save(str(reference))
    target = tmp_path / "o.docx"
    markdown_to_docx("body\n", target, reference_doc=reference)
    document = Document(str(target))
    assert [p.text for p in document.paragraphs] == ["body"]
    assert document.sections[0].left_margin == 914400 * 2


def test_no_reference_uses_the_default_template(tmp_path: Path) -> None:
    target = tmp_path / "o.docx"
    markdown_to_docx(
        "# H\n", target, metadata={"title": "Doc", "author": "Me"}
    )
    document = Document(str(target))
    assert document.core_properties.title == "Doc"
    assert document.core_properties.author == "Me"


def _rows_that_cannot_split(path: Path) -> list[bool]:
    body = Document(str(path)).element.body
    return [
        row.find(f"{qn('w:trPr')}/{qn('w:cantSplit')}") is not None
        for row in body.iter(qn("w:tr"))
    ]


def test_every_table_row_is_written_whole(tmp_path: Path) -> None:
    target = tmp_path / "o.docx"
    markdown_to_docx("| a | b |\n|---|---|\n| 1 | 2 |\n| 3 | 4 |\n", target)
    assert _rows_that_cannot_split(target) == [True, True, True]


def test_a_frame_row_around_a_table_still_breaks(tmp_path: Path) -> None:
    path = tmp_path / "o.docx"
    document = Document()
    frame = document.add_table(rows=1, cols=1)
    frame.cell(0, 0).add_table(rows=2, cols=1)
    document.save(str(path))
    keep_docx_rows_whole(path)
    keep_docx_rows_whole(path)
    assert _rows_that_cannot_split(path) == [False, True, True]
    rows = Document(str(path)).element.body.iter(qn("w:tr"))
    assert [len(row.findall(f".//{qn('w:cantSplit')}")) for row in rows] == [
        2,
        1,
        1,
    ]
