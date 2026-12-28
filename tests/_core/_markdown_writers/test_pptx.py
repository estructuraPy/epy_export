"""The public PPTX entry point."""

from __future__ import annotations

from pathlib import Path
from typing import Any, cast

from pptx import Presentation
from pptx.util import Emu

from epy_export._core._markdown_writers._html_reader import citation_setup
from epy_export._core._markdown_writers._pptx import markdown_to_pptx


def _title(slide: Any) -> str:
    return slide.shapes.title.text


def _reference(tmp_path: Path) -> Path:
    deck = Presentation()
    layout = deck.slide_layouts[1]
    title = deck.slides.add_slide(layout).shapes.title
    assert title is not None
    title.text = "sample"
    deck.slide_width = Emu(12192000)
    path = tmp_path / "ref.pptx"
    deck.save(str(path))
    return path


def test_a_reference_deck_keeps_its_size_and_loses_its_slides(
    tmp_path: Path,
) -> None:
    target = tmp_path / "o.pptx"
    markdown_to_pptx(
        "## Only\n\nbody\n", target, reference_doc=_reference(tmp_path)
    )
    deck = Presentation(str(target))
    assert deck.slide_width == 12192000
    assert [_title(s) for s in deck.slides] == ["Only"]


def test_no_reference_uses_the_default_template(tmp_path: Path) -> None:
    target = tmp_path / "o.pptx"
    markdown_to_pptx(
        "## A\n\nx\n", target, metadata={"title": "Doc", "author": "Me"}
    )
    deck = Presentation(str(target))
    assert deck.core_properties.title == "Doc"
    assert deck.core_properties.author == "Me"
    assert [s.slide_layout.name for s in deck.slides] == [
        "Title Slide",
        "Title and Content",
    ]


def test_metadata_is_optional(tmp_path: Path) -> None:
    target = tmp_path / "o.pptx"
    markdown_to_pptx("## A\n\nx\n", target)
    deck = Presentation(str(target))
    assert deck.core_properties.title == ""
    assert len(deck.slides) == 1


def test_citations_and_language_reach_the_slides(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@book{k, author={Doe, Jane}, title={T}, year={2020},"
        " publisher={P}}\n",
        encoding="utf-8",
    )
    target = tmp_path / "o.pptx"
    markdown_to_pptx(
        "## A\n\nsee [@k] and note[^1]\n\n## Refs\n\n::: {#refs}\n:::\n\n"
        "[^1]: nota\n",
        target,
        citations=citation_setup(bib, "ieee", "es"),
        lang="es",
    )
    deck = Presentation(str(target))
    texts = [
        cast(Any, shape).text_frame.text
        for slide in deck.slides
        for shape in slide.shapes
        if shape.has_text_frame
    ]
    assert any("[1]" in t and "see" in t for t in texts)
    assert any("Doe" in t for t in texts)
    assert _title(deck.slides[-1]) == "Notas"
