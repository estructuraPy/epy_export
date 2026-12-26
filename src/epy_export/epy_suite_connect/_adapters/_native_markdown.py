"""Markdown to HTML and DOCX, in process, for the applications.

This replaces the external Pandoc call the applications used to make.
The engines live in ``_core/_html_reader``, ``_core/_docx`` and
``_core/_mdcite``; they need the ``markdown`` extra (markdown-it-py,
mdit-py-plugins, linkify-it-py, Pygments, python-docx). Each function
here imports them on first use, so the door itself still loads with
nothing installed, and a missing package is a named
:class:`MarkdownEngineError`, not an ``ImportError`` from deep inside.
"""

from __future__ import annotations

from collections.abc import Mapping
from pathlib import Path

from ..._core._markdown_writers._cite_bibtex import BibtexError
from ..._core._markdown_writers._cite_style import (
    StyleError as CitationStyleError,
)

__all__ = [
    "BibtexError",
    "CitationStyleError",
    "MarkdownEngineError",
    "citation_style_names",
    "keep_docx_rows_whole",
    "latex_support_preamble",
    "markdown_to_docx",
    "markdown_to_html",
    "markdown_to_latex",
]


class MarkdownEngineError(RuntimeError):
    """A package of the ``markdown`` extra is not installed."""


def _missing(error: ImportError) -> MarkdownEngineError:
    return MarkdownEngineError(
        "the Markdown engine needs the 'markdown' extra of epy_export "
        f"(pip install epy_export[markdown]): {error}"
    )


def citation_style_names() -> tuple[str, ...]:
    """Return the ids of the citation styles the engine formats."""
    from ..._core._markdown_writers._cite_style import (
        load_styles,  # noqa: PLC0415
    )

    return load_styles().names


def keep_docx_rows_whole(path: Path) -> None:
    """Keep every table row of a Word document on one page.

    Args:
        path: The ``.docx`` to rewrite in place.

    Raises:
        MarkdownEngineError: The ``markdown`` extra is not installed.
    """
    try:
        from ..._core._markdown_writers._docx import (  # noqa: PLC0415
            keep_docx_rows_whole as keep,
        )
    except ImportError as error:
        raise _missing(error) from error
    keep(path)


def markdown_to_html(
    source: str,
    *,
    bibliography: Path | None = None,
    csl: str | Path | None = None,
    lang: str = "en",
    section_divs: bool = True,
    number_sections: bool = False,
) -> str:
    """Render Pandoc-flavoured Markdown to an HTML body.

    Args:
        source: The Markdown text, without front matter.
        bibliography: A BibTeX file to resolve ``@key`` citations from,
            or ``None`` for no citations.
        csl: A citation style id (see :func:`citation_style_names`) or
            the path of a ``.csl`` file, whose citation family selects
            the nearest declared style; ``None`` uses the default.
        lang: Language of the generated citation terms (``en``/``es``).
        section_divs: Wrap each heading and its content in a
            ``<section>`` as Pandoc's ``--section-divs`` does.
        number_sections: Prefix every heading with its section number in
            a ``header-section-number`` span, as Pandoc's
            ``--number-sections`` does.

    Returns:
        The HTML body, with no ``<html>`` wrapper.

    Raises:
        MarkdownEngineError: The ``markdown`` extra is not installed.
        BibtexError: The bibliography is not valid BibTeX.
        OSError: The bibliography file cannot be read.
        CitationStyleError: ``csl`` names no style.
    """
    try:
        from ..._core._markdown_writers._html_reader import (  # noqa: PLC0415
            citation_setup,
        )
        from ..._core._markdown_writers._html_reader import (
            markdown_to_html as render,
        )
    except ImportError as error:
        raise _missing(error) from error
    setup = citation_setup(bibliography, csl, lang)
    return render(
        source,
        setup,
        section_divs=section_divs,
        number_sections=number_sections,
    )


def markdown_to_docx(
    source: str,
    target: Path,
    *,
    bibliography: Path | None = None,
    csl: str | Path | None = None,
    lang: str = "en",
    base_dir: Path | None = None,
    reference_doc: Path | None = None,
    metadata: Mapping[str, str] | None = None,
) -> None:
    """Write Pandoc-flavoured Markdown to a Word document.

    Args:
        source: The Markdown text, without front matter.
        target: The ``.docx`` to write.
        bibliography: A BibTeX file for ``@key`` citations, or ``None``.
        csl: A citation style id or a ``.csl`` path, as for
            :func:`markdown_to_html`.
        lang: Language of the generated citation terms.
        base_dir: Where relative image paths resolve.
        reference_doc: A ``.docx`` whose styles and page setup the
            output uses; ``None`` uses python-docx's default template.
        metadata: ``title``, ``subtitle``, ``author`` and ``date`` for
            the title block and the document properties.

    Raises:
        MarkdownEngineError: The ``markdown`` extra is not installed.
        BibtexError: The bibliography is not valid BibTeX.
        OSError: The bibliography file cannot be read.
        CitationStyleError: ``csl`` names no style.
        ValueError: An image is in a format Word cannot embed.
    """
    try:
        from ..._core._markdown_writers._docx import (
            markdown_to_docx as write,  # noqa: PLC0415
        )
        from ..._core._markdown_writers._html_reader import (
            citation_setup,  # noqa: PLC0415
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
    )


def latex_support_preamble() -> str:
    """Return the preamble lines the :func:`markdown_to_latex` body needs.

    They load the packages the body uses (math, graphics, tables, links,
    strike-through) and define the ``epyreferences`` list of the
    bibliography. A document class that already loads one of them is
    unaffected by the repeat as long as the caller guards its own load.

    Raises:
        MarkdownEngineError: The ``markdown`` extra is not installed.
    """
    try:
        from ..._core._markdown_writers._latex import (
            SUPPORT_PREAMBLE,  # noqa: PLC0415
        )
    except ImportError as error:
        raise _missing(error) from error
    return SUPPORT_PREAMBLE


def markdown_to_latex(
    source: str,
    *,
    bibliography: Path | None = None,
    csl: str | Path | None = None,
    lang: str = "en",
    base_dir: Path | None = None,
) -> str:
    r"""Render Pandoc-flavoured Markdown to the body of a LaTeX document.

    The body has no ``\documentclass``: the caller owns the class, the
    title block and the packages (see :func:`latex_support_preamble`).
    Citations are written as their formatted text and the bibliography
    as an ``epyreferences`` list, so no BibTeX run is needed.

    Args:
        source: The Markdown text, without front matter.
        bibliography: A BibTeX file for ``@key`` citations, or ``None``.
        csl: A citation style id or a ``.csl`` path, as for
            :func:`markdown_to_html`.
        lang: Language of the generated citation terms.
        base_dir: Where relative image paths resolve.

    Returns:
        The LaTeX body.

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
        from ..._core._markdown_writers._latex import (  # noqa: PLC0415
            markdown_to_latex as write,
        )
    except ImportError as error:
        raise _missing(error) from error
    return write(
        source, citation_setup(bibliography, csl, lang), base_dir=base_dir
    )
