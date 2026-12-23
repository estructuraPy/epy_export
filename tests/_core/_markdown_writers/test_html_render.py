"""The HTML writer: Pandoc's markup for each construct."""

from __future__ import annotations

from epy_export._core._markdown_writers._cite_formatter import Run
from epy_export._core._markdown_writers._html_reader import markdown_to_html
from epy_export._core._markdown_writers._html_render import runs_html


def _p(source: str) -> str:
    return markdown_to_html(source, section_divs=False)


def test_runs_html_nests_marks() -> None:
    html = runs_html(
        [Run("a<b", italic=True, bold=True, sup=True, href="http://x")]
    )
    assert html == (
        '<a href="http://x"><sup><strong><em>a&lt;b</em></strong></sup></a>'
    )


def test_footnotes_use_pandocs_markup() -> None:
    html = _p("A[^a] and B[^b].\n\n[^a]: First.\n[^b]: Second.\n")
    assert (
        '<a href="#fn1" class="footnote-ref" id="fnref1" '
        'role="doc-noteref"><sup>1</sup></a>' in html
    )
    assert (
        '<section id="footnotes" class="footnotes footnotes-end-of-document"'
    ) in html
    assert (
        '<li id="fn2"><p>Second.<a href="#fnref2" class="footnote-back"'
    ) in html


def test_a_second_reference_to_a_note_gets_its_own_anchor() -> None:
    html = _p("A[^a] again[^a].\n\n[^a]: Once.\n")
    assert 'id="fnref1-1"' in html
    assert 'href="#fnref1-1"' in html


def test_highlighted_code_unknown_languages_and_raw_blocks() -> None:
    html = _p(
        "```python\nx = 1\n```\n\n```{.python .numberLines}\ny = 2\n```\n"
    )
    assert '<div class="sourceCode" id="cb1">' in html
    assert 'id="cb2"' in html
    assert 'class="sourceCode python numberLines"' in html
    plain = _p("```\nno <lang>\n```\n\n```nolang-xyz\nabc\n```\n")
    assert "<pre><code>no &lt;lang&gt;\n</code></pre>" in plain
    assert '<pre class="nolang-xyz"><code>abc\n</code></pre>' in plain
    raw = _p(
        '```{=html}\n<div class="page-break"></div>\n```\n\n'
        "```{=latex}\n\\newpage\n```\n"
    )
    assert '<div class="page-break"></div>' in raw
    assert "newpage" not in raw


def test_links_lists_and_definition_lists() -> None:
    html = _p(
        "See https://example.com and <https://auto.org>.\n\n"
        "3. three\n4. four\n\n- x\n\n1. one\n\n- a\n\n  para\n\n"
        "Term\n: Meaning\n"
    )
    assert 'class="uri"' in html
    assert '<ol type="1" start="3">' in html
    assert '<ol type="1">' in html
    assert "<dt>Term</dt>" in html


def test_pipe_table_cells_carry_alignment_in_pandoc_style() -> None:
    html = _p("| a | b | c |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n")
    assert '<th style="text-align: left;">a</th>' in html
    assert '<td style="text-align: center;">2</td>' in html
    assert '<td style="text-align: right;">3</td>' in html


def test_images_with_titles_and_attributes() -> None:
    html = _p('Text ![alt *x*](p.png "Title"){.c}\n')
    assert 'title="Title"' in html
    assert 'class="c"' in html
    assert 'alt="alt x"' in html


def test_task_items_that_are_loose_keep_their_label() -> None:
    html = _p("- [ ] one\n\n- [x] two\n")
    assert html.count("<label>") == 2
    assert html.count("</label></li>") == 2


def test_html_blocks_and_inline_html_pass_through() -> None:
    html = _p('<div class="x">\n\nraw *md*\n\n</div>\n\nA <b>bold</b> text\n')
    assert '<div class="x">' in html
    assert "<b>bold</b>" in html


def test_nested_task_items_close_their_own_label() -> None:
    html = _p("- [ ] outer\n  - [x] inner\n  - plain\n- [ ] last\n")
    assert html.count("</label></li>") == 3
    assert html.count("</label>") == 3
    assert "<li>plain</li>" in html


def test_a_code_span_breaks_only_after_underscore_dot_comma_bracket() -> None:
    html = _p("Call `render_function(Mapping[str, Any]).x` and `plain`.\n")

    assert (
        "<code>render_<wbr>function(Mapping[<wbr>str,<wbr> Any]).<wbr>x"
        "</code>" in html
    )
    assert "<code>plain</code>" in html
    assert "<wbr>" not in _p("```\nrender_function\n```\n")
