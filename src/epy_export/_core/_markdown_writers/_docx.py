"""Pandoc-flavoured Markdown to a ``.docx`` file, in process.

The writer reads the same tokens as the HTML writer and builds the
document with python-docx on top of a reference document that carries
the styles. Declared differences from Pandoc's DOCX writer:

* list markers are written as text with a hanging indent, not as Word
  numbering definitions, so a list renders the same on any reference
  document;
* equations are converted from LaTeX by this package's own parser (see
  ``_omml``); a command it does not know is written as literal text,
  as Pandoc does;
* a ``page-break`` ``<div>`` becomes a real page break (Pandoc dropped
  it); other raw HTML is dropped, as in Pandoc;
* callouts are one-cell tables with a coloured rule, not styled divs;
* images must be a format Word embeds (PNG, JPEG, GIF, BMP, TIFF); a
  vector image has to be rasterised by the caller.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from docx import Document
from docx.document import Document as DocxDocument
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

from epy_export._core._markdown_writers._docx_writer import DocxWriter
from epy_export._core._markdown_writers._html_reader import (
    CitationSetup,
    parse_markdown,
)

__all__ = ["keep_docx_rows_whole", "markdown_to_docx"]


def _clear_body(document: DocxDocument) -> None:
    """Drop the sample content of a reference document, keep the section."""
    body = document.element.body
    for child in list(body):
        if not child.tag.endswith("}sectPr"):
            body.remove(child)


def _keep_rows_whole(document: DocxDocument) -> None:
    """Forbid Word to split a table row across pages.

    A row that holds another table (the frame Quarto puts around a
    captioned table) is left as it is: it has to break with that table. A
    row taller than a page still breaks, as the Word format defines.
    """
    for row in document.element.body.iter(qn("w:tr")):
        if next(row.iter(qn("w:tbl")), None) is not None:
            continue
        props = row.get_or_add_trPr()
        if props.find(qn("w:cantSplit")) is None:
            props.append(OxmlElement("w:cantSplit"))


def keep_docx_rows_whole(path: Path) -> None:
    """Rewrite the ``.docx`` at ``path`` so no table row splits across pages.

    Args:
        path: A Word document, whatever program wrote it.
    """
    document = Document(str(path))
    _keep_rows_whole(document)
    document.save(str(path))


def markdown_to_docx(
    source: str,
    target: Path,
    *,
    citations: CitationSetup | None = None,
    base_dir: Path | None = None,
    reference_doc: Path | None = None,
    metadata: Mapping[str, str] | None = None,
) -> None:
    """Write ``source`` to ``target`` as a Word document.

    Args:
        source: Pandoc-flavoured Markdown without front matter.
        target: The ``.docx`` to write.
        citations: Where citations are resolved, or ``None``.
        base_dir: Where relative image paths resolve.
        reference_doc: A ``.docx`` whose styles, fonts and page setup
            the output uses; ``None`` uses python-docx's own default.
        metadata: Front-matter values (``title``, ``subtitle``,
            ``author``, ``date``) for the title block and the document
            properties.
    """
    meta = dict(metadata or {})
    tokens = parse_markdown(source, citations, section_divs=False)
    document = Document(str(reference_doc)) if reference_doc else Document()
    _clear_body(document)
    writer = DocxWriter(document, tokens, base_dir)
    writer.write(meta)
    writer.attach_footnotes()
    props = document.core_properties
    if meta.get("title"):
        props.title = meta["title"]
    if meta.get("author"):
        props.author = meta["author"]
    _keep_rows_whole(document)
    document.save(str(target))
