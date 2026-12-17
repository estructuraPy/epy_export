"""Section numbers for headings, as Pandoc's ``--number-sections``."""

from __future__ import annotations

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from markdown_it.token import Token

__all__ = ["install"]


def _number_headings(state: StateCore) -> None:
    """Prefix every numbered heading with its ``1.2.3`` section number."""
    counters = [0] * 6
    for position, token in enumerate(state.tokens):
        if token.type != "heading_open":
            continue
        if "unnumbered" in str(token.attrs.get("class", "")).split():
            continue
        level = int(token.tag[1])
        counters[level - 1] += 1
        for deeper in range(level, 6):
            counters[deeper] = 0
        number = ".".join(str(n) for n in counters[:level])
        inline = state.tokens[position + 1]
        opened = Token("span_open", "span", 1)
        opened.attrs = {"class": "header-section-number"}
        text = Token("text", "", 0)
        text.content = number
        closing = Token("span_close", "span", -1)
        gap = Token("text", "", 0)
        gap.content = " "
        kept = inline.children or []
        inline.children = [opened, text, closing, gap, *kept]


def install(md: MarkdownIt) -> None:
    """Register the numbering rule on ``md`` (after the inline pass)."""
    md.core.ruler.push("pandoc_number_sections", _number_headings)
