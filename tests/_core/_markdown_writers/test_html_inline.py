"""Inline rules: math, spans, scripts and citations."""

from __future__ import annotations

import pytest

from epy_export._core._markdown_writers._html_inline import parse_cite_items
from epy_export._core._markdown_writers._html_reader import markdown_to_html


def _p(source: str) -> str:
    return markdown_to_html(source, section_divs=False)


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("Value $x^2$ here", r'<span class="math inline">\(x^2\)</span>'),
        (r"Value \(y\) here", r'<span class="math inline">\(y\)</span>'),
        ("Show $$a<b$$ now", r'<span class="math display">\[a&lt;b\]</span>'),
        (r"Show \[z\] now", r'<span class="math display">\[z\]</span>'),
    ],
)
def test_math_in_all_four_spellings(source: str, expected: str) -> None:
    assert expected in _p(source)


def test_display_math_may_span_lines() -> None:
    html = _p("$$\nE = mc^2 \\tag{1} $$ []{#eq-e}")
    assert (
        '<span class="math display">\\[\nE = mc^2 \\tag{1} \\]</span>'
    ) in html
    assert '<span id="eq-e"></span>' in html


@pytest.mark.parametrize(
    "source",
    [
        "It costs $5 and $10 today",
        "A lone $ sign and $ another",
        r"Escaped \$x\$ stays",
        "Empty $$ here",
        r"Open \( never closed",
        r"Open \[ never closed",
        r"Odd \q escape",
        "Space after $ x$",
    ],
)
def test_text_that_is_not_math_stays_text(source: str) -> None:
    assert "math" not in _p(source)


def test_a_dollar_followed_by_a_digit_does_not_close_math() -> None:
    assert r"\(a\)" in _p("$a$ then 5$ and $b$7 end")


def test_bracketed_spans_carry_attributes() -> None:
    html = _p("A [word]{.hl #w} here and [x]{not attrs}")
    assert '<span id="w" class="hl">word</span>' in html
    assert "[x]{not attrs}" in html


def test_a_span_without_a_closing_brace_is_text() -> None:
    assert "[x]{.open" in _p("A [x]{.open here")


def test_a_raw_marker_is_not_a_span() -> None:
    assert "<span" not in _p("A [x]{=html} here")


def test_subscript_and_superscript() -> None:
    html = _p("H~2~O and x^2^ and ~~gone~~ and a ~b c~ and ^[note]")
    assert "H<sub>2</sub>O" in html
    assert "x<sup>2</sup>" in html
    assert "<del>gone</del>" in html
    assert "a ~b c~" in html
    assert "footnote-ref" in html


def test_an_unclosed_script_mark_is_text() -> None:
    assert "x^2" in _p("x^2 and 5^ ^")
    assert "~" in _p("a ~ b ~~ c")
    assert "<sup>" not in _p("x^2")


def test_script_with_escaped_space() -> None:
    assert "<sup>a b</sup>" in _p("x^a\\ b^")


def test_cite_items_are_parsed() -> None:
    items = parse_cite_items("see @a, p. 3; -@b")
    assert items == [
        {"key": "a", "prefix": "see", "suffix": "p. 3", "suppress": False},
        {"key": "b", "prefix": "", "suffix": "", "suppress": True},
    ]
    assert parse_cite_items("no key here") is None
    assert parse_cite_items("@a; plain text") is None


def test_citations_stay_as_written_without_a_bibliography() -> None:
    html = _p("See [@smith2020, p. 3] and @lee2018.")
    assert 'data-cites="smith2020"' in html
    assert "[@smith2020, p. 3]" in html
    assert ">@lee2018</span>" in html


@pytest.mark.parametrize(
    "source",
    [
        "mail me at user@example.com please",
        "A [plain bracket] and [a@b] text",
        "A lone @ sign",
    ],
)
def test_text_that_only_looks_like_a_citation_is_not_one(source: str) -> None:
    assert 'class="citation"' not in _p(source)


def test_an_escaped_dollar_does_not_close_math() -> None:
    assert r"\(a \$ b\)" in _p(r"Cost $a \$ b$ end")


def test_inline_rules_work_inside_link_labels() -> None:
    html = _p("[a $x$ [w]{.c} H~2~O](http://x.org)")
    assert '<a href="http://x.org">' in html
    assert '<span class="math inline">' in html
    assert "<sub>2</sub>" in html


def test_a_bracket_citing_and_not_citing_is_text() -> None:
    assert '[<span class="citation"' in _p("A [@a; plain] text")


def test_a_bracket_followed_by_a_target_is_not_a_bracket_citation() -> None:
    assert '<a href="http://x.org"' in _p("A [@a](http://x.org) b")
    assert "]{.c}" in _p("A [@a]{.c} b")
