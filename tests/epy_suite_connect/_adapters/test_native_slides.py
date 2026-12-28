"""The door's in-process slide functions."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest
from pptx import Presentation

from epy_export.epy_suite_connect import (
    MarkdownEngineError,
    markdown_to_pptx,
    markdown_to_slides_html,
)

BIB = (
    "@article{k1, author={Doe, Jane}, title={Some Title}, journal={J}, "
    "year={2020}}\n"
)


def test_slides_html_has_slide_sections_and_citations(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(BIB, encoding="utf-8")
    html = markdown_to_slides_html(
        "## One\n\nSee [@k1].\n\n::: incremental\n- a\n:::\n\n"
        "## References\n\n::: {#refs}\n:::\n",
        bibliography=bib,
        csl="ieee",
        slide_level=2,
        incremental=False,
    )
    assert html.count("<section id=") == 2
    assert 'class="slide level2"' in html
    assert '<li class="fragment">a</li>' in html
    assert 'class="csl-entry"' in html


def test_slides_html_without_citations() -> None:
    assert "<section" in markdown_to_slides_html("## A\n\nx\n")


def test_pptx_round_trip(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(BIB, encoding="utf-8")
    target = tmp_path / "o.pptx"
    markdown_to_pptx(
        "## One\n\nSee [@k1].\n",
        target,
        bibliography=bib,
        csl="apa",
        lang="en",
        base_dir=tmp_path,
        metadata={"title": "T"},
        slide_level=2,
    )
    deck = Presentation(str(target))
    title = deck.slides[0].shapes.title
    assert title is not None
    assert title.text == "T"
    assert len(deck.slides) == 2


def test_a_missing_extra_is_a_named_error(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setitem(
        sys.modules, "epy_export._core._markdown_writers._html_reader", None
    )
    with pytest.raises(MarkdownEngineError, match="markdown"):
        markdown_to_slides_html("## A\n")
    with pytest.raises(MarkdownEngineError, match="markdown"):
        markdown_to_pptx("## A\n", tmp_path / "o.pptx")
