"""Pandoc-flavoured Markdown to the ``<section>`` markup of a reveal.js deck.

The HTML writer of this package family writes a document; a slide deck
needs the same tokens shaped as reveal.js reads them. This module reshapes
the token stream before it is rendered, the way Pandoc's reveal.js writer
did:

* a heading at or above the slide level opens a ``<section class="slide
  levelN">`` that carries the heading's id, classes and ``key=value``
  pairs (as ``data-key``, so ``background-image`` and ``transition`` reach
  reveal); deeper headings stay plain headings of their slide, and a
  level-1 section holds the level-2 slides under it (a vertical stack);
* ``::: notes`` becomes ``<aside class="notes">``;
* ``::: incremental`` (or ``incremental=True``) gives every list item the
  ``fragment`` class, ``::: nonincremental`` takes it away again; the
  wrapper div itself disappears;
* a ``. . .`` paragraph is a pause: everything after it up to the next
  pause or the end of the slide is wrapped in ``<div class="fragment">``.

Declared differences from Pandoc: the fragment wrapper is a ``div`` around
the blocks of the pause (Pandoc classes each block); nested lists inside an
incremental div are incremental too; the footnote section stays at the end
of the document as one more section.
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence

from markdown_it.token import Token

from epy_export._core._markdown_writers._html_reader import (
    CitationSetup,
    build_parser,
)

__all__ = ["markdown_to_slides_html", "reshape_for_slides"]

_PAUSE = re.compile(r"^\.[ \t]+\.[ \t]+\.$")
_MODES = {"incremental": True, "nonincremental": False}


def _html(content: str) -> Token:
    token = Token("html_block", "", 0)
    token.block = True
    token.content = content
    return token


def _is_pause(tokens: Sequence[Token], index: int) -> bool:
    """Whether ``tokens[index]`` opens a paragraph that is ``. . .``."""
    return (
        tokens[index].type == "paragraph_open"
        and tokens[index + 1].type == "inline"
        and bool(_PAUSE.match(tokens[index + 1].content.strip()))
    )


def _section_open(token: Token) -> Token:
    """Build the ``<section>`` of a slide heading and strip the heading."""
    level = int(token.tag[1])
    attrs = dict(token.attrs)
    token.attrs = {}
    ident = html.escape(str(attrs.pop("id", "")), quote=True)
    extra = str(attrs.pop("class", ""))
    classes = html.escape(f"slide level{level} {extra}".strip(), quote=True)
    data = "".join(
        f" data-{html.escape(key.removeprefix('data-'))}="
        f'"{html.escape(str(value), quote=True)}"'
        for key, value in attrs.items()
    )
    return _html(f'<section id="{ident}" class="{classes}"{data}>\n')


def reshape_for_slides(
    tokens: Sequence[Token], *, slide_level: int, incremental: bool
) -> list[Token]:
    """Shape a document's tokens as the markup of reveal.js slides.

    Args:
        tokens: The tokens of the document (parsed without section divs).
        slide_level: The heading level that starts a slide; shallower
            headings start a stack of slides.
        incremental: Whether lists reveal one item at a time unless a
            ``::: nonincremental`` div says otherwise.

    Returns:
        The reshaped token list, ready for the HTML renderer.
    """
    out: list[Token] = []
    sections: list[int] = []
    modes = [incremental]
    wrappers: list[str] = []
    fragment = False
    depth = 0
    index = 0

    def close_fragment() -> None:
        nonlocal fragment
        if fragment:
            out.append(_html("</div>\n"))
            fragment = False

    while index < len(tokens):
        token = tokens[index]
        if depth == 0 and token.type == "footnote_block_open":
            close_fragment()
            out.extend(_html("</section>\n") for _ in sections)
            sections.clear()
        elif depth == 0 and token.type == "heading_open":
            level = int(token.tag[1])
            if level <= slide_level:
                close_fragment()
                while sections and sections[-1] >= level:
                    sections.pop()
                    out.append(_html("</section>\n"))
                out.append(_section_open(token))
                sections.append(level)
        elif depth == 0 and _is_pause(tokens, index):
            close_fragment()
            out.append(_html('<div class="fragment">\n'))
            fragment = True
            index += 3
            continue
        if token.type == "div_open":
            classes = str(token.attrs.get("class", "")).split()
            if "notes" in classes:
                out.append(_html('<aside class="notes">\n'))
                wrappers.append("</aside>\n")
                modes.append(modes[-1])
            else:
                mode = next((_MODES[c] for c in classes if c in _MODES), None)
                left = [c for c in classes if c not in _MODES]
                token.attrs.pop("class", None)
                if left:
                    token.attrs["class"] = " ".join(left)
                if token.attrs:
                    out.append(token)
                    wrappers.append("")
                else:
                    wrappers.append("-")
                modes.append(modes[-1] if mode is None else mode)
            depth += 1
            index += 1
            continue
        if token.type == "div_close":
            closing = wrappers.pop()
            modes.pop()
            depth -= 1
            if closing == "":
                out.append(token)
            elif closing != "-":
                out.append(_html(closing))
            index += 1
            continue
        if token.type == "list_item_open" and modes[-1]:
            token.attrs["class"] = "fragment"
        depth += token.nesting
        out.append(token)
        index += 1
    close_fragment()
    out.extend(_html("</section>\n") for _ in sections)
    return out


def markdown_to_slides_html(
    source: str,
    citations: CitationSetup | None = None,
    *,
    slide_level: int = 2,
    incremental: bool = False,
) -> str:
    """Render ``source`` to the ``<section>`` markup of a reveal.js deck.

    Args:
        source: Pandoc-flavoured Markdown without front matter.
        citations: Where citations are resolved, or ``None``.
        slide_level: The heading level that starts a slide.
        incremental: Whether lists reveal one item at a time by default.

    Returns:
        The markup of the slides (no ``<html>`` or reveal wrapper).
    """
    parser = build_parser(citations, section_divs=False)
    tokens = reshape_for_slides(
        parser.parse(source, {}),
        slide_level=slide_level,
        incremental=incremental,
    )
    return str(parser.renderer.render(tokens, parser.options, {}))
