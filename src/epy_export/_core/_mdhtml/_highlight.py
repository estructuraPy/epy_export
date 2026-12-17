"""Syntax-highlighted code in the markup Pandoc writes.

Pygments tokenises; the token types are mapped to the short classes
(``kw``, ``st``, ``co``...) that the document style sheets already
colour, and every line is wrapped the way Pandoc wraps it, with its own
anchor, so a stylesheet written for one reads the other.
"""

from __future__ import annotations

import html
import json
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any

from pygments.lexers import get_lexer_by_name
from pygments.token import Keyword, _TokenType
from pygments.util import ClassNotFound

__all__ = ["highlight_lines", "language_known"]

_FILE = (
    Path(__file__).resolve().parents[2]
    / "_config"
    / "_mappings"
    / "markdown_highlight.epyson"
)


@cache
def _data() -> Mapping[str, Any]:
    data: Mapping[str, Any] = json.loads(_FILE.read_text(encoding="utf-8"))
    return data


def language_known(name: str) -> bool:
    """Return True when Pygments has a lexer called ``name``."""
    try:
        get_lexer_by_name(name)
    except ClassNotFound:
        return False
    return True


def _css_class(kind: _TokenType, value: str) -> str:
    """Return the short class of a token, or ``""`` for plain text."""
    data = _data()
    classes: Mapping[str, str] = data["token_classes"]
    if kind in Keyword and value in data["control_flow"]:
        return "cf"
    node: _TokenType | None = kind
    while node is not None and node:
        name = str(node).removeprefix("Token.")
        if name in classes:
            return classes[name]
        node = node.parent
    return ""


def highlight_lines(code: str, language: str, block_id: str) -> str:
    """Return the ``<span>`` lines of ``code``, Pandoc style.

    Args:
        code: The source text.
        language: A Pygments language name (see :func:`language_known`).
        block_id: The id of the enclosing block (``cb1``); each line's
            anchor is ``<block_id>-<n>``.

    Returns:
        The HTML for the inside of ``<code>``.
    """
    lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
    lines: list[list[tuple[str, str]]] = [[]]
    for kind, value in lexer.get_tokens(code):
        css = _css_class(kind, value)
        pieces = value.split("\n")
        for position, piece in enumerate(pieces):
            if position:
                lines.append([])
            if not piece:
                continue
            text = html.escape(piece, quote=False).replace('"', "&quot;")
            row = lines[-1]
            if row and row[-1][0] == css:
                row[-1] = (css, row[-1][1] + text)
            else:
                row.append((css, text))
    if lines and not lines[-1]:
        lines.pop()
    out: list[str] = []
    for number, parts in enumerate(lines, start=1):
        ident = f"{block_id}-{number}"
        anchor = (
            f'<a href="#{ident}" aria-hidden="true" tabindex="-1"></a>'
        )
        body = "".join(
            f'<span class="{css}">{text}</span>' if css else text
            for css, text in parts
        )
        out.append(f'<span id="{ident}">{anchor}{body}</span>')
    return "\n".join(out)
