"""Pandoc-flavoured Markdown to a ``.pptx`` file, in process.

The writer reads the same tokens as the HTML and Word writers and builds
the deck with python-pptx on top of a reference deck that carries the
master, layouts, fonts and colours. Declared differences from Pandoc's
PowerPoint writer:

* a slide takes one of four layouts: Section Header (a heading above the
  slide level), Two Content (``::: columns``), Title and Content, and the
  Title Slide of the front matter; a slide with text and a table or
  pictures splits the body frame, text above, shapes below (Pandoc chose
  among more layouts by content);
* equations are converted from LaTeX by this package's own parser (see
  ``_docx_omml``); a command it does not know is written as literal
  text, as Pandoc does;
* ``::: notes`` becomes the speaker notes of the slide as plain text
  paragraphs; footnotes go to a last slide;
* a list is never animated (PowerPoint has no per-item reveal in a file
  that carries no animation timing), whether or not it is marked
  incremental;
* images must be a format PowerPoint embeds (PNG, JPEG, GIF, BMP, TIFF);
  a missing file becomes an italic ``[alt]`` text box;
* with no reference deck the python-pptx default template (4:3) is used.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from pptx import Presentation
from pptx.presentation import Presentation as PresentationType

from epy_export._core._markdown_writers._html_reader import (
    CitationSetup,
    build_parser,
)
from epy_export._core._markdown_writers._pptx_model import split_slides
from epy_export._core._markdown_writers._pptx_writer import PptxWriter

__all__ = ["markdown_to_pptx"]


def _clear_slides(deck: PresentationType) -> None:
    """Drop the sample slides of a reference deck, keep its layouts."""
    slides = deck.slides._sldIdLst
    for entry in list(slides):
        deck.part.drop_rel(entry.rId)
        slides.remove(entry)


def markdown_to_pptx(
    source: str,
    target: Path,
    *,
    citations: CitationSetup | None = None,
    base_dir: Path | None = None,
    reference_doc: Path | None = None,
    metadata: Mapping[str, str] | None = None,
    slide_level: int = 2,
    lang: str = "en",
) -> None:
    """Write ``source`` to ``target`` as a PowerPoint deck.

    Args:
        source: Pandoc-flavoured Markdown without front matter.
        target: The ``.pptx`` to write.
        citations: Where citations are resolved, or ``None``.
        base_dir: Where relative image paths resolve.
        reference_doc: A ``.pptx`` whose master, layouts and theme the deck
            takes; ``None`` uses the python-pptx default template.
        metadata: Front-matter values; ``title``, ``subtitle``, ``author``
            and ``date`` make the title slide.
        slide_level: The heading level that starts a slide.
        lang: The document language (``en`` or ``es``).
    """
    values = dict(metadata or {})
    deck = Presentation(str(reference_doc) if reference_doc else None)
    _clear_slides(deck)
    tokens = build_parser(citations, section_divs=False).parse(source, {})
    slides, notes = split_slides(tokens, slide_level)
    writer = PptxWriter(deck, base_dir, lang, slide_level)
    writer.title_slide(values)
    for spec in slides:
        writer.slide(spec)
    writer.notes_slide(notes)
    properties = deck.core_properties
    properties.title = values.get("title", "")
    properties.author = values.get("author", "")
    deck.save(str(target))
