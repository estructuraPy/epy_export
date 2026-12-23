"""The public DOCX entry point."""

from __future__ import annotations

from pathlib import Path

from docx import Document

from epy_export._core._markdown_writers._docx import markdown_to_docx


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
