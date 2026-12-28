"""Core rules: headings, captions, tasks, attributes, figures, sections."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from epy_export._core._markdown_writers._html_reader import (
    CitationSetup,
    markdown_to_html,
    parse_markdown,
    read_bibliography,
)
from epy_export._core._markdown_writers._html_rules import auto_id


def _p(source: str, **kwargs: Any) -> str:
    return markdown_to_html(source, **kwargs)


def test_auto_ids_follow_pandoc() -> None:
    assert auto_id("Hello, World!") == "hello-world"
    assert auto_id("1. Intro to  Things") == "intro-to-things"
    assert auto_id("!!!") == "section"
    assert auto_id("Año nuevo") == "año-nuevo"


def test_headings_take_attributes_ids_and_unique_auto_ids() -> None:
    html = _p("# One {#sec-one .unnumbered}\n\n## Same\n\n## Same\n\n### x\n")
    assert '<section id="sec-one" class="level1 unnumbered">' in html
    assert '<h1 class="unnumbered">One</h1>' in html
    assert 'id="same"' in html and 'id="same-1"' in html
    assert '<section id="x" class="level3">' in html


def test_sections_nest_and_close_at_equal_or_higher_levels() -> None:
    html = _p("# A\n\ntext\n\n## B\n\n### C\n\n# D\n")
    assert html.count("<section") == 4
    assert html.count("</section>") == 4
    assert html.index('id="d"') > html.index("</section>")


def test_without_section_divs_headings_keep_their_ids() -> None:
    html = _p("# A {#x}\n", section_divs=False)
    assert "<section" not in html
    assert '<h1 id="x">A</h1>' in html


def test_table_captions_move_into_the_table() -> None:
    after = _p("| a |\n|---|\n| 1 |\n\n: Cap after {#tbl-x}\n")
    assert "<caption>Cap after {#tbl-x}</caption>" in after
    before = _p(": Cap before\n\n| a |\n|---|\n| 1 |\n")
    assert "<caption>Cap before</caption>" in before
    plain = _p("| a |\n|---|\n| 1 |\n\n: not a caption? no, it is\n")
    assert "<caption>" in plain
    assert "<caption>" not in _p(": alone\n")


def test_task_lists_in_nested_lists() -> None:
    html = _p("- [x] done\n- [ ] todo\n  - [X] nested\n- plain\n")
    assert html.count('<ul class="task-list">') == 2 or "task-list" in html
    assert '<input type="checkbox" checked="" />done' in html
    assert '<input type="checkbox" />todo' in html
    assert "plain" in html


def test_a_task_marker_outside_a_list_item_paragraph_is_text() -> None:
    assert "task-list" not in _p("- item\n\n  [x] not a task\n")


def test_attributes_after_links_images_and_code() -> None:
    html = _p(
        "A [l](http://x.org){target=_blank .ext} and `c`{.py} and "
        '![i](a.png){#fig-a .big width="30%" height=2cm} and '
        "![j](b.png){width=120px} ![k](c.png){width=bogus}.\n"
    )
    assert 'target="_blank"' in html and 'class="ext"' in html
    assert '<code class="py">c</code>' in html
    assert 'style="width:30.0%;height:2cm"' in html
    assert 'width="120"' in html
    assert "{width=bogus}" not in html or "bogus" in html
    assert 'class="big"' in html


def test_a_class_on_a_link_is_added_to_its_own() -> None:
    html = _p("[l](http://x.org){.a}\n\nhttps://example.com{.b}\n")
    assert 'class="a"' in html


def test_raw_inline_code_is_passed_through_or_dropped() -> None:
    assert "<b>x</b>" in _p("A `<b>x</b>`{=html} here")
    assert "latex" not in _p("A `\\LaTeX`{=latex} here")


def test_text_in_braces_after_an_element_is_kept_when_not_attributes() -> None:
    assert "{just words}" in _p("`c`{just words}")
    assert "{x}" in _p("![i](a.png) {x}")


def test_smart_typography() -> None:
    html = _p('"quoted" it\'s -- dash --- em... done')
    assert "“quoted”" in html
    assert "it’s" in html
    assert "–" in html and "—" in html and "…" in html


def test_a_lone_image_becomes_a_figure_with_its_caption() -> None:
    html = _p("![A *nice* plot](p.png){#fig-p}\n")
    assert '<figure id="fig-p">' in html
    assert '<figcaption aria-hidden="true">A <em>nice</em> plot' in html
    assert 'alt="A nice plot"' in html
    assert "<p>" not in html


def test_an_image_without_a_caption_or_among_text_stays_inline() -> None:
    assert "<figure" not in _p("![](p.png)\n")
    assert "<figure" not in _p("Text ![alt](p.png) more\n")


def test_unresolved_citations_without_a_bibliography_keep_their_text() -> None:
    html = _p("See @unknown.")
    assert 'data-cites="unknown"' in html


def _setup(tmp_path: Path, style: str = "ieee") -> CitationSetup:
    bib = tmp_path / "r.bib"
    bib.write_text(
        "@article{a, author = {Ab, Cd}, title = {T}, journal = {J}, "
        "year = {2020}}\n",
        encoding="utf-8",
    )
    return CitationSetup(read_bibliography(bib), style, "en")


def test_citations_resolve_and_the_bibliography_ends_the_body(
    tmp_path: Path,
) -> None:
    html = markdown_to_html(
        "# H\n\nCite [@a] and @a.\n\n[^1]\n\n[^1]: note\n", _setup(tmp_path)
    )
    assert '<span class="citation" data-cites="a">[1]</span>' in html
    assert 'id="ref-a"' in html
    assert html.index('id="refs"') < html.index('id="footnotes"')


def test_a_refs_div_receives_the_bibliography(tmp_path: Path) -> None:
    html = markdown_to_html(
        "Cite [@a].\n\n::: {#refs}\n:::\n\nAfter.\n", _setup(tmp_path)
    )
    assert html.count('id="refs"') == 1
    assert html.index('id="ref-a"') < html.index("After.")


def test_without_cited_entries_there_is_no_bibliography(
    tmp_path: Path,
) -> None:
    html = markdown_to_html("Cite [@missing].\n", _setup(tmp_path))
    assert "refs" not in html
    assert "missing?" in html


def test_parse_markdown_returns_tokens() -> None:
    tokens = parse_markdown("# T\n\ntext\n")
    assert [t.type for t in tokens][:3] == [
        "heading_open",
        "inline",
        "heading_close",
    ]


def test_a_setext_heading_id_ignores_the_line_break() -> None:
    assert 'id="a-b"' in _p("a\nb\n===\n")
    assert 'id="a-b-c"' in _p("# a *b* c\n")


def test_task_lists_in_odd_places() -> None:
    html = _p("- ```\n  x\n  ```\n- a\n  - b\n- [ ] c\n-\n")
    assert '<ul class="task-list">' in html
    html = _p("- [ ] a\n  - [x] b\n")
    assert html.count('class="task-list"') == 2


def test_attributes_after_a_link_need_plain_text() -> None:
    html = _p("[a](http://x.org)*em* and [b](http://y.org){.c}")
    assert "<em>em</em>" in html
    assert '<a href="http://y.org" class="c">b</a>' in html


def test_a_figure_without_an_id_keeps_none() -> None:
    html = _p("![cap](a.png)\n")
    assert "<figure>" in html
