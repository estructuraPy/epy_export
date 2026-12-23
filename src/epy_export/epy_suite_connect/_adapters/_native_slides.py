"""Markdown to reveal.js slides and PowerPoint, in process.

The slide writers live in ``_core/_slides`` and ``_core/_pptx`` and
need the ``markdown`` extra, like the document writers in
:mod:`._native_markdown`; a missing package is the same named
:class:`MarkdownEngineError`.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ._native_markdown import _missing

__all__ = ["markdown_to_pptx", "markdown_to_slides_html"]


def markdown_to_slides_html(
    source: str,
    *,
    bibliography: Path | None = None,
    csl: str | Path | None = None,
    lang: str = "en",
    slide_level: int = 2,
    incremental: bool = False,
) -> str:
    """Render Pandoc-flavoured Markdown to the ``<section>`` markup of slides.

    The equivalent of Pandoc's reveal.js writer without ``--standalone``:
    a heading at or above ``slide_level`` opens a ``<section class="slide
    levelN">`` carrying its id, classes and ``key=value`` pairs
    (``data-*``), ``::: notes`` becomes ``<aside class="notes">``,
    ``::: incremental`` makes list items fragments and ``. . .`` pauses.

    Args:
        source: The Markdown text, without front matter.
        bibliography: A BibTeX file for ``@key`` citations, or ``None``.
        csl: A citation style id or a ``.csl`` path, as for
            :func:`markdown_to_html`.
        lang: Language of the generated citation terms.
        slide_level: The heading level that starts a slide.
        incremental: Whether lists reveal one item at a time by default.

    Returns:
        The markup of the slides, with no ``<html>`` or reveal wrapper.

    Raises:
        MarkdownEngineError: The ``markdown`` extra is not installed.
        BibtexError: The bibliography is not valid BibTeX.
        OSError: The bibliography file cannot be read.
        CitationStyleError: ``csl`` names no style.
    """
    try:
        from ..._core._markdown_writers._html_reader import (
            citation_setup,  # noqa: PLC0415
        )
        from ..._core._markdown_writers._slides import (  # noqa: PLC0415
            markdown_to_slides_html as render,
        )
    except ImportError as error:
        raise _missing(error) from error
    return render(
        source,
        citation_setup(bibliography, csl, lang),
        slide_level=slide_level,
        incremental=incremental,
    )


def markdown_to_pptx(
    source: str,
    target: Path,
    *,
    bibliography: Path | None = None,
    csl: str | Path | None = None,
    lang: str = "en",
    base_dir: Path | None = None,
    reference_doc: Path | None = None,
    metadata: Mapping[str, str] | None = None,
    slide_level: int = 2,
) -> None:
    """Write Pandoc-flavoured Markdown to a PowerPoint deck.

    Args:
        source: The Markdown text, without front matter.
        target: The ``.pptx`` to write.
        bibliography: A BibTeX file for ``@key`` citations, or ``None``.
        csl: A citation style id or a ``.csl`` path, as for
            :func:`markdown_to_html`.
        lang: Language of the generated terms (``en``/``es``).
        base_dir: Where relative image paths resolve.
        reference_doc: A ``.pptx`` whose master, layouts, fonts and colours
            the deck takes; ``None`` uses python-pptx's default template.
        metadata: ``title``, ``subtitle``, ``author`` and ``date`` for the
            title slide and the document properties.
        slide_level: The heading level that starts a slide.

    Raises:
        MarkdownEngineError: The ``markdown`` extra is not installed.
        BibtexError: The bibliography is not valid BibTeX.
        OSError: The bibliography file cannot be read.
        CitationStyleError: ``csl`` names no style.
        ValueError: The reference deck lacks a layout the writer uses, or
            an image is in a format PowerPoint cannot embed.
    """
    try:
        from ..._core._markdown_writers._html_reader import (
            citation_setup,  # noqa: PLC0415
        )
        from ..._core._markdown_writers._pptx import (  # noqa: PLC0415
            markdown_to_pptx as write,
        )
    except ImportError as error:
        raise _missing(error) from error
    write(
        source,
        target,
        citations=citation_setup(bibliography, csl, lang),
        base_dir=base_dir,
        reference_doc=reference_doc,
        metadata=metadata,
        slide_level=slide_level,
        lang=lang,
    )
