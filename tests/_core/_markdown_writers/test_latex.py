"""The public LaTeX entry point."""

from __future__ import annotations

from pathlib import Path

from epy_export._core._markdown_writers._html_reader import citation_setup
from epy_export._core._markdown_writers._latex import (
    SUPPORT_PREAMBLE,
    markdown_to_latex,
)

BIB = (
    "@article{a, author = {Ab, Cd}, title = {T}, journal = {J}, year = 2020}\n"
)


def test_a_heading_and_a_paragraph_become_a_body() -> None:
    assert markdown_to_latex("# Head\n\ntext\n") == (
        "\\section{Head}\\label{head}\n\ntext\n"
    )


def test_citations_resolve_and_the_bibliography_follows(
    tmp_path: Path,
) -> None:
    path = tmp_path / "r.bib"
    path.write_text(BIB, encoding="utf-8")
    out = markdown_to_latex("See [@a].\n", citation_setup(path, "ieee", "en"))
    assert "See [1]." in out
    assert "\\begin{epyreferences}{0}" in out


def test_the_support_preamble_defines_the_references_list() -> None:
    assert "\\newenvironment{epyreferences}" in SUPPORT_PREAMBLE
    assert "\\usepackage{longtable}" in SUPPORT_PREAMBLE
