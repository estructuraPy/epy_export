"""The package entry points of the Markdown to HTML path."""

from __future__ import annotations

from pathlib import Path

import pytest

from epy_export._core._markdown_writers._cite_style import StyleError
from epy_export._core._markdown_writers._html_reader import (
    CitationSetup,
    build_parser,
    citation_setup,
    markdown_to_html,
    read_bibliography,
)

BIB = (
    "@article{a, author = {Ab, Cd}, title = {T}, journal = {J}, year = 2020}\n"
)


def test_no_bibliography_means_no_citation_setup() -> None:
    assert citation_setup(None, "apa", "en") is None


def test_a_bibliography_and_a_style_build_a_setup(tmp_path: Path) -> None:
    path = tmp_path / "r.bib"
    path.write_text(BIB, encoding="utf-8")
    setup = citation_setup(path, "apa", "es")
    assert isinstance(setup, CitationSetup)
    assert setup.style == "apa"
    assert setup.lang == "es"
    assert "a" in read_bibliography(path)
    default = citation_setup(path, None, "en")
    assert default is not None and default.style == "ieee"
    html = markdown_to_html("See [@a].", setup)
    assert "(Ab, 2020)" in html


def test_an_unknown_style_is_refused(tmp_path: Path) -> None:
    path = tmp_path / "r.bib"
    path.write_text(BIB, encoding="utf-8")
    with pytest.raises(StyleError):
        citation_setup(path, "no-such-style", "en")


def test_the_parser_is_rebuilt_per_call() -> None:
    assert build_parser() is not build_parser()


def test_a_missing_linkify_is_named(monkeypatch: pytest.MonkeyPatch) -> None:
    import markdown_it.main

    monkeypatch.setattr(markdown_it.main, "linkify_it", None)
    with pytest.raises(StyleError, match="linkify"):
        build_parser()


def test_building_a_parser_and_reading_a_slide_deck_is_bounded() -> None:
    """A UI that renders on every edit must never wait on the reader.

    The slide editor renders synchronously on load and on each change, so
    the parser build and one parse have a bound a hang would break: a full
    suite once stalled inside ``build_parser``.
    """
    import time

    from epy_export._core._markdown_writers._html_reader import build_parser

    started = time.perf_counter()
    for _ in range(50):
        build_parser(None, section_divs=False).parse("# Hello\n\n- a\n", {})
    assert time.perf_counter() - started < 5.0

