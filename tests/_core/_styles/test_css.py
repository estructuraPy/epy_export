"""The small CSS text helpers: numbers, property names and rule blocks."""

from __future__ import annotations

import pytest

from epy_export._core._styles._css import num, role_var, rule, var_name


@pytest.mark.parametrize(
    ("value", "text"),
    [
        (11.0, "11"),
        (0.5, "0.5"),
        (7.0875, "7.088"),
        (12.3454, "12.345"),
        (-0.0001, "0"),
        (0.0, "0"),
        (-2.5, "-2.5"),
    ],
)
def test_numbers_are_written_short(value: float, text: str) -> None:
    assert num(value) == text


@pytest.mark.parametrize(
    ("prefix", "name", "expected"),
    [
        ("", "ink_muted", "--epy-ink-muted"),
        ("font", "header_footer", "--epy-font-header-footer"),
        ("size", "h1", "--epy-size-h1"),
    ],
)
def test_a_property_name_replaces_underscores(
    prefix: str, name: str, expected: str
) -> None:
    assert var_name(prefix, name) == expected


def test_a_role_variable_references_its_property() -> None:
    assert role_var("table_head_fill") == "var(--epy-table-head-fill)"


def test_a_rule_writes_one_declaration_per_line() -> None:
    assert rule("h1, h2", [("color", "red"), ("margin", "0")]) == (
        "h1, h2 {\n  color: red;\n  margin: 0;\n}"
    )
    assert rule("p", []) == "p {\n}"
