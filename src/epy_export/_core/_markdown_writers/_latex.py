r"""Pandoc-flavoured Markdown to the body of a LaTeX document, in process.

The writer reads the same tokens as the HTML and Word writers and emits
LaTeX with ``\section`` headings, ``figure`` and ``longtable``
environments, ``\footnote`` notes, the formatted citations and a
``epyreferences`` bibliography list. Declared differences from Pandoc's
LaTeX writer:

* the output is a body, never a standalone document: the caller owns
  the class, the title block and the packages (:data:`SUPPORT_PREAMBLE`
  lists what the body needs beyond the class);
* code blocks are plain ``verbatim`` (no syntax highlighting);
* citations are the formatted text of the declared styles, not
  ``\cite`` keys, so no BibTeX run is needed;
* raw ``{=latex}`` blocks and spans pass through; other raw formats are
  dropped.
"""

from __future__ import annotations

from pathlib import Path

from epy_export._core._markdown_writers._html_reader import (
    CitationSetup,
    parse_markdown,
)
from epy_export._core._markdown_writers._latex_writer import (
    SUPPORT_PREAMBLE,
    LatexWriter,
)

__all__ = ["SUPPORT_PREAMBLE", "markdown_to_latex"]


def markdown_to_latex(
    source: str,
    citations: CitationSetup | None = None,
    *,
    base_dir: Path | None = None,
) -> str:
    r"""Render ``source`` to a LaTeX body.

    Args:
        source: Pandoc-flavoured Markdown without front matter.
        citations: Where citations are resolved, or ``None``.
        base_dir: Where relative image paths resolve.

    Returns:
        The LaTeX of the body (no ``\documentclass``).
    """
    tokens = parse_markdown(source, citations, section_divs=False)
    return LatexWriter(tokens, base_dir).render()
