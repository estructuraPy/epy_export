"""Small CSS text helpers shared by the style translators."""

from __future__ import annotations

from collections.abc import Sequence

__all__ = ["Declarations", "num", "role_var", "rule", "var_name"]

Declarations = Sequence[tuple[str, str]]


def num(value: float) -> str:
    """Format a number for CSS: three decimals at most, no trailing zeros."""
    text = f"{value:.3f}".rstrip("0").rstrip(".")
    return "0" if text in {"", "-0"} else text


def var_name(prefix: str, name: str) -> str:
    """Return the custom property ``--epy-<prefix>-<name>`` of a role."""
    return (
        f"--epy-{prefix}-{name.replace('_', '-')}"
        if prefix
        else (f"--epy-{name.replace('_', '-')}")
    )


def role_var(role: str) -> str:
    """Return ``var(--epy-<role>)`` for a palette role."""
    return f"var({var_name('', role)})"


def rule(selector: str, declarations: Declarations) -> str:
    """Return one CSS rule with one declaration per line."""
    body = "".join(f"  {prop}: {value};\n" for prop, value in declarations)
    return f"{selector} {{\n{body}}}"
