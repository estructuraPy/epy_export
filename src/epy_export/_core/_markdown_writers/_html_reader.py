"""Pandoc-flavoured Markdown to HTML, in process.

The apps of the document family write Markdown in Pandoc's dialect
(fenced divs, bracketed spans, attribute blocks, grid tables, math in
four spellings, footnotes, citations). This package reads that dialect
with markdown-it and writes the HTML body Pandoc's HTML5 writer wrote,
so the style sheets and the preview need no change.

What is supported and what is not is the module list of this package:
``_inline`` and ``_block`` add the syntax, ``_rules`` shapes the token
stream, ``_render`` writes it. Declared differences from Pandoc:

* grid-table cells hold inline text only (no lists or code inside);
* ``fancy_lists`` other than decimal markers, example lists, line
  blocks and abbreviations are not recognised;
* pipe tables carry no ``<colgroup>`` of relative widths;
* a bibliography entry follows the declared citation styles, not a CSL
  interpreter (see ``markdown_citation_styles.epyson``).
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from markdown_it import MarkdownIt
from markdown_it.token import Token
from mdit_py_plugins.deflist import deflist_plugin
from mdit_py_plugins.footnote import footnote_plugin

from epy_export._core._markdown_writers import (
    _html_block as _block,
)
from epy_export._core._markdown_writers import (
    _html_inline as _inline,
)
from epy_export._core._markdown_writers import (
    _html_number as _number,
)
from epy_export._core._markdown_writers import (
    _html_render as _render,
)
from epy_export._core._markdown_writers import (
    _html_rules as _rules,
)
from epy_export._core._markdown_writers._cite_bibtex import (
    BibEntry,
    parse_bibtex,
)
from epy_export._core._markdown_writers._cite_formatter import Bibliography
from epy_export._core._markdown_writers._cite_style import (
    StyleError,
    load_styles,
)

__all__ = [
    "CitationSetup",
    "build_parser",
    "citation_setup",
    "markdown_to_html",
    "parse_markdown",
    "read_bibliography",
]


class CitationSetup:
    """The bibliography a document cites from, and how it is written.

    Attributes:
        entries: The ``.bib`` entries by key.
        style: A declared citation style short name.
        lang: The document language (selects locale terms).
    """

    def __init__(
        self, entries: Mapping[str, BibEntry], style: str | None, lang: str
    ) -> None:
        """Hold the entries; ``style=None`` selects the default style."""
        self.entries = entries
        self.style = style or load_styles().default
        self.lang = lang

    def bibliography(self) -> Bibliography:
        """Return a fresh :class:`Bibliography` (one per document)."""
        return Bibliography(self.entries, self.style, self.lang)


def citation_setup(
    bibliography: Path | None,
    csl: str | Path | None,
    lang: str,
) -> CitationSetup | None:
    """Build the citation setup of a document.

    Args:
        bibliography: The ``.bib`` file, or ``None`` for a document that
            cites nothing.
        csl: A declared style name, a ``.csl`` path or ``None``.
        lang: The document language.

    Returns:
        The setup, or ``None`` when there is no bibliography.
    """
    if bibliography is None:
        return None
    entries = read_bibliography(bibliography)
    return CitationSetup(entries, load_styles().resolve(csl), lang)


def read_bibliography(path: Path) -> dict[str, BibEntry]:
    """Read the entries of a ``.bib`` file."""
    return parse_bibtex(path.read_text(encoding="utf-8"))


def build_parser(
    citations: CitationSetup | None = None,
    *,
    section_divs: bool = True,
    number_sections: bool = False,
) -> MarkdownIt:
    """Return a parser for the Pandoc dialect.

    Args:
        citations: Where ``@key`` citations are resolved; ``None`` leaves
            them as written.
        section_divs: Wrap each heading and its content in a
            ``<section>`` (Pandoc's ``--section-divs``).
        number_sections: Prefix each heading with its section number in a
            ``header-section-number`` span (Pandoc's ``--number-sections``).
    """
    md = MarkdownIt(
        "commonmark", {"html": True, "typographer": True, "linkify": True}
    )
    md.enable(["table", "strikethrough", "linkify", "smartquotes"])
    if md.linkify is None:
        raise StyleError("linkify-it-py is required for bare links")
    md.linkify.set({"fuzzy_link": False, "fuzzy_email": False})
    md.disable("replacements")
    md.use(footnote_plugin)
    md.use(deflist_plugin)
    _inline.install(md)
    _block.install(md)
    bibliography = citations.bibliography() if citations else None
    _rules.install(md, bibliography, section_divs=section_divs)
    if number_sections:
        _number.install(md)
    _render.install(md)
    return md


def parse_markdown(
    source: str,
    citations: CitationSetup | None = None,
    *,
    section_divs: bool = False,
) -> list[Token]:
    """Parse ``source`` into the token stream the writers read."""
    return build_parser(citations, section_divs=section_divs).parse(source, {})


def markdown_to_html(
    source: str,
    citations: CitationSetup | None = None,
    *,
    section_divs: bool = True,
    number_sections: bool = False,
) -> str:
    """Render ``source`` to an HTML body.

    Args:
        source: Pandoc-flavoured Markdown without front matter.
        citations: Where citations are resolved, or ``None``.
        section_divs: Wrap headings in ``<section>`` elements.
        number_sections: Number the headings (``1``, ``1.1``, ...).

    Returns:
        The HTML of the body (no ``<html>`` or ``<head>``).
    """
    parser = build_parser(
        citations, section_divs=section_divs, number_sections=number_sections
    )
    return parser.render(source)
