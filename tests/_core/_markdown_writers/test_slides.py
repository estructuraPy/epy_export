"""Markdown to the ``<section>`` markup of reveal.js slides."""

from __future__ import annotations

from pathlib import Path

from epy_export._core._markdown_writers._html_reader import citation_setup
from epy_export._core._markdown_writers._slides import markdown_to_slides_html


def test_a_heading_opens_a_slide_that_carries_its_attributes() -> None:
    html = markdown_to_slides_html(
        '## Title {#t .slide-x .center background-image="a.png" '
        'data-foo="1"}\n\ntext\n'
    )
    assert (
        '<section id="t" class="slide level2 slide-x center" '
        'data-background-image="a.png" data-foo="1">' in html
    )
    assert "<h2>Title</h2>" in html
    assert html.count("<section") == html.count("</section>") == 1


def test_a_level_one_heading_stacks_the_slides_under_it() -> None:
    html = markdown_to_slides_html("# Part\n\n## A\n\n## B\n\n# Next\n")
    assert html.count("<section") == 4
    assert html.index('class="slide level1"') < html.index(
        'class="slide level2"'
    )
    assert html.count("</section>") == 4


def test_a_deeper_heading_stays_inside_its_slide() -> None:
    html = markdown_to_slides_html("## A\n\n### Sub\n\ntext\n")
    assert html.count("<section") == 1
    assert '<h3 id="sub">Sub</h3>' in html
    html3 = markdown_to_slides_html("## A\n\n### Sub\n", slide_level=3)
    assert html3.count("<section") == 2


def test_notes_become_an_aside() -> None:
    html = markdown_to_slides_html(
        "## A\n\n::: {.notes}\nSay *this*\n:::\n\nafter\n"
    )
    assert '<aside class="notes">' in html
    assert "<em>this</em>" in html
    assert "</aside>" in html
    assert 'class="notes"' in html and "<div" not in html


def test_an_incremental_div_makes_fragments_and_disappears() -> None:
    html = markdown_to_slides_html(
        "## A\n\n::: incremental\n- x\n  - deep\n- y\n:::\n\n- plain\n"
    )
    assert html.count('<li class="fragment">') == 3
    assert "<li>plain</li>" in html
    assert "incremental" not in html
    assert "<div" not in html


def test_the_default_can_be_incremental_and_a_div_turns_it_off() -> None:
    html = markdown_to_slides_html(
        "## A\n\n- x\n\n::: nonincremental\n- still\n:::\n",
        incremental=True,
    )
    assert '<li class="fragment">x</li>' in html
    assert "<li>still</li>" in html


def test_a_div_with_other_classes_keeps_them() -> None:
    html = markdown_to_slides_html(
        "## A\n\n::: {.incremental .card}\n- x\n:::\n"
    )
    assert '<div class="card">' in html
    assert '<li class="fragment">x</li>' in html
    assert "</div>" in html


def test_a_pause_wraps_what_follows_in_a_fragment() -> None:
    html = markdown_to_slides_html(
        "## A\n\none\n\n. . .\n\ntwo\n\n. . .\n\nthree\n\n## B\n\nfour\n"
    )
    assert html.count('<div class="fragment">') == 2
    assert ". . ." not in html
    assert html.count("</div>") == 2
    second = html.index("<h2>B</h2>")
    assert html.rindex("</div>") < second


def test_a_pause_inside_a_block_is_text() -> None:
    html = markdown_to_slides_html("## A\n\n> . . .\n")
    assert "fragment" not in html
    assert ". . ." in html


def test_a_paragraph_of_a_pause_lookalike_is_kept() -> None:
    html = markdown_to_slides_html("## A\n\n. . . more\n")
    assert "fragment" not in html


def test_footnotes_close_every_slide_and_stay_at_the_end() -> None:
    html = markdown_to_slides_html("# P\n\n## A\n\nx[^1]\n\n[^1]: note\n")
    assert html.index('id="footnotes"') > html.rindex("</section>\n<section")
    assert html.count("<section") == html.count("</section>")


def test_citations_resolve(tmp_path: Path) -> None:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@book{k, author={Doe, Jane}, title={T}, year={2020},"
        " publisher={P}}\n",
        encoding="utf-8",
    )
    html = markdown_to_slides_html(
        "## A\n\nsee [@k]\n\n## References\n\n::: {#refs}\n:::\n",
        citation_setup(bib, "ieee", "en"),
    )
    assert 'id="refs"' in html
    assert "csl-entry" in html
    assert html.count("<section") == 2
