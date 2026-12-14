"""Shared constants and a tiny reader for the flat CSS the core writes."""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

LAYOUT_IDS = (
    "academic",
    "classic",
    "corporate",
    "creative",
    "handwritten",
    "minimal",
    "professional",
    "quotation",
    "scientific",
    "technical",
)
_BLOCK = re.compile(r"([^{}]+)\{([^{}]*)\}")
_DECLARATION = re.compile(r"([\w-]+):\s*(.+?);\n")


def parse_css(css: str) -> list[tuple[str, dict[str, str]]]:
    """Return ``(selector, declarations)`` for every block of ``css``."""
    return [
        (
            match.group(1).strip(),
            dict(_DECLARATION.findall(match.group(2).strip() + "\n")),
        )
        for match in _BLOCK.finditer(css)
    ]


def declared(css: str, selector: str) -> dict[str, str]:
    """Return the merged declarations of every block named ``selector``."""
    merged: dict[str, str] = {}
    for name, declarations in parse_css(css):
        if name == selector:
            merged.update(declarations)
    return merged


def variables(css: str) -> dict[str, str]:
    """Return the custom properties of the ``:root`` block."""
    return declared(css, ":root")


def thaw(value: Any) -> Any:
    """Return a mutable deep copy of a frozen layout."""
    if isinstance(value, Mapping):
        return {key: thaw(item) for key, item in value.items()}
    if isinstance(value, (list, tuple)):
        return [thaw(item) for item in value]
    return value


def edited(
    layout: Mapping[str, Any],
    edits: Mapping[str, Any] | None = None,
    drop: Sequence[str] = (),
) -> dict[str, Any]:
    """Return a copy of ``layout`` with dotted-path edits and drops."""
    copy = thaw(layout)
    for path, value in (edits or {}).items():
        *parents, last = path.split(".")
        node = copy
        for part in parents:
            node = node.setdefault(part, {})
        node[last] = value
    for path in drop:
        *parents, last = path.split(".")
        node = copy
        for part in parents:
            node = node[part]
        del node[last]
    return copy
