"""Fenced divs and grid tables."""

from __future__ import annotations

from epy_export._core._markdown_writers._html_attrs import Attrs
from epy_export._core._markdown_writers._html_block import div_attrs
from epy_export._core._markdown_writers._html_reader import markdown_to_html


def _p(source: str) -> str:
    return markdown_to_html(source, section_divs=False)


def test_div_attrs_turn_width_into_a_style() -> None:
    attrs = Attrs("i", ("c",), (("width", "50%"), ("data-x", "1")))
    assert div_attrs(attrs) == {
        "id": "i",
        "class": "c",
        "style": "width:50%;",
        "data-x": "1",
    }
    assert div_attrs(Attrs()) == {}


def test_a_fenced_div_with_attributes_and_a_class_shorthand() -> None:
    html = _p("::: {#box .a .b}\ninside\n:::\n\n::: warning\nsecond\n:::\n")
    assert '<div id="box" class="a b">' in html
    assert '<div class="warning">' in html
    assert "<p>inside</p>" in html


def test_divs_nest_and_close_in_order() -> None:
    html = _p(
        '::: {.columns}\n:::: {.column width="50%"}\nleft\n::::\n'
        ':::: {.column width="50%"}\nright\n::::\n:::\n'
    )
    assert html.count('<div class="column" style="width:50%;">') == 2
    assert html.count("</div>") == 3


def test_an_unclosed_div_runs_to_the_end() -> None:
    html = _p("::: {.open}\ntext\n")
    assert '<div class="open">' in html
    assert "<p>text</p>" in html


def test_colons_inside_a_code_fence_do_not_close_a_div() -> None:
    html = _p("::: {.d}\n```\n:::\n```\nafter\n:::\n")
    assert "<p>after</p>" in html
    assert html.rstrip().endswith("</div>")


def test_colons_that_are_not_a_div_stay_text() -> None:
    assert "<div" not in _p("::: not a div here\n")
    assert "<div" not in _p("    ::: indented code\n")
    assert "<div" not in _p("::: {bad attrs not closed\n")


def test_a_div_can_interrupt_a_paragraph() -> None:
    html = _p("para\n::: {.x}\nin\n:::\n")
    assert '<div class="x">' in html


GRID = """\
+------+------+
| a    | b    |
+======+======+
| 1    | 2    |
| one  |      |
+------+------+
| 3    | 4    |
+------+------+
"""


def test_grid_table_with_header_and_multiline_cells() -> None:
    html = _p(GRID)
    assert '<table style="width:18%;">' in html
    assert html.count('<col style="width: 9%" />') == 2
    assert "<thead>" in html and "<th>a</th>" in html
    assert "<td>1\none</td>" in html
    assert "<td>3</td>" in html


def test_grid_table_alignment_comes_from_the_header_rule() -> None:
    html = _p(
        "+------+------+------+\n| a    | b    | c    |\n"
        "+:=====+:====:+=====:+\n| 1    | 2    | 3    |\n"
        "+------+------+------+\n"
    )
    assert 'style="text-align: left;"' in html
    assert 'style="text-align: center;"' in html
    assert 'style="text-align: right;"' in html


def test_a_grid_table_without_a_header_has_only_a_body() -> None:
    html = _p("+---+---+\n| a | b |\n+---+---+\n")
    assert "<thead>" not in html
    assert "<tbody>" in html


def test_grid_tables_that_are_not_valid_stay_text() -> None:
    assert "<table" not in _p("+---+---+\n| a | b |\n")
    assert "<table" not in _p("+---+---+\n| spans two\n+---+---+\n")
    assert "<table" not in _p("+---+---+\n+---+---+\n")
    assert "<table" not in _p("    +---+---+\n    | a | b |\n    +---+---+\n")


def test_a_grid_row_that_breaks_its_borders_is_text() -> None:
    assert "<table" not in _p(
        "+---+---+\n| a | b |\n+---+---+\n| c |\n+---+---+\n"
    )


def test_a_grid_table_whose_header_rule_comes_first_has_no_head() -> None:
    html = _p("+---+---+\n+===+===+\n| a | b |\n+---+---+\n")
    assert "<thead>" not in html
