"""Pygments tokens written as Pandoc's highlighted lines."""

from __future__ import annotations

from epy_export._core._markdown_writers._html_highlight import (
    highlight_lines,
    language_known,
)


def test_known_and_unknown_languages() -> None:
    assert language_known("python")
    assert not language_known("not-a-language-at-all")


def test_python_code_gets_short_classes_and_line_anchors() -> None:
    html = highlight_lines(
        'def f(x):\n    return "s" + 1  # c\n', "python", "cb7"
    )
    assert '<span id="cb7-1"><a href="#cb7-1" aria-hidden="true"' in html
    assert '<span class="kw">def</span>' in html
    assert '<span class="cf">return</span>' in html
    assert '<span class="st">&quot;s&quot;</span>' in html or (
        '<span class="st">"s"</span>' in html
    )
    assert '<span class="dv">1</span>' in html
    assert '<span class="co"># c</span>' in html
    assert html.count("<span id=") == 2


def test_a_multi_line_token_is_split_per_line_and_blank_lines_kept() -> None:
    html = highlight_lines('"""a\nb"""\n\nx = 1\n', "python", "cb1")
    assert html.count("<span id=") == 4
    assert (
        '<span id="cb1-3"><a href="#cb1-3" aria-hidden="true" '
        'tabindex="-1"></a></span>'
    ) in html


def test_text_without_trailing_newline() -> None:
    assert highlight_lines("x", "python", "cb2").count("<span id=") == 1
