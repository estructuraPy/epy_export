"""A Markdown document cut into slides.

Headings at or above the slide level start a slide (a heading above it
starts a section header). Speaker notes, columns and footnotes are taken
out of the flow so the writer places each where PowerPoint keeps it.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import accumulate

from markdown_it.token import Token

from epy_export._core._markdown_writers._pptx_text import plain_text

__all__ = ["SlideSpec", "split_slides"]

_PAUSE = re.compile(r"^\.[ \t]+\.[ \t]+\.$")


@dataclass
class SlideSpec:
    """One slide of the deck.

    Attributes:
        level: The heading level that opened it (0 when no heading did).
        title: The heading's ``inline`` token, or ``None``.
        blocks: The block tokens of the slide body, outside any column.
        columns: The block tokens of each ``::: column``.
        notes: Speaker-notes paragraphs as plain text.
    """

    level: int
    title: Token | None
    blocks: list[Token] = field(default_factory=list)
    columns: list[list[Token]] = field(default_factory=list)
    notes: list[str] = field(default_factory=list)


def _end(tokens: Sequence[Token], start: int) -> int:
    depths = accumulate(token.nesting for token in tokens[start:])
    return start + next(i for i, depth in enumerate(depths) if depth == 0)


def _classes(token: Token) -> list[str]:
    return str(token.attrs.get("class", "")).split()


def _collect(tokens: Sequence[Token], slide: SlideSpec) -> None:
    """Sort the blocks of a slide into body, columns and notes."""
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.type == "div_open":
            end = _end(tokens, index)
            inner = tokens[index + 1 : end]
            classes = _classes(token)
            if "notes" in classes:
                slide.notes.extend(
                    plain_text(t.children or [])
                    for t in inner
                    if t.type == "inline"
                )
            elif "columns" in classes:
                for found, close in _columns(inner):
                    slide.columns.append(list(inner[found + 1 : close]))
            else:
                _collect(inner, slide)
            index = end + 1
            continue
        end = _end(tokens, index) if token.nesting == 1 else index
        if (
            token.type == "paragraph_open"
            and tokens[index + 1].type == "inline"
            and _PAUSE.match(tokens[index + 1].content.strip())
        ):
            index = end + 1
            continue
        slide.blocks.extend(tokens[index : end + 1])
        index = end + 1


def _columns(inner: Sequence[Token]) -> list[tuple[int, int]]:
    """Return ``(open, close)`` indexes of the ``::: column`` divs."""
    found: list[tuple[int, int]] = []
    index = 0
    while index < len(inner):
        if inner[index].type == "div_open":
            end = _end(inner, index)
            if "column" in _classes(inner[index]):
                found.append((index, end))
            index = end
        index += 1
    return found


def split_slides(
    tokens: Sequence[Token], slide_level: int
) -> tuple[list[SlideSpec], dict[int, list[Token]]]:
    """Cut a token stream into slides.

    Args:
        tokens: The tokens of the document (parsed without section divs).
        slide_level: The heading level that starts a slide.

    Returns:
        The slides in order and the footnotes by their number.
    """
    slides: list[SlideSpec] = []
    notes: dict[int, list[Token]] = {}
    current = SlideSpec(0, None)
    body: list[Token] = []

    def flush() -> None:
        _collect(body, current)
        body.clear()
        if current.title is not None or current.blocks or current.columns:
            slides.append(current)

    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.type == "footnote_block_open":
            end = _end(tokens, index)
            at = index + 1
            while at < end:
                close = _end(tokens, at)
                notes[tokens[at].meta["id"] + 1] = list(tokens[at + 1 : close])
                at = close + 1
            index = end + 1
            continue
        if token.type == "heading_open" and int(token.tag[1]) <= slide_level:
            flush()
            current = SlideSpec(
                int(token.tag[1]),
                tokens[index + 1],
            )
            index += 3
            continue
        end = _end(tokens, index) if token.nesting == 1 else index
        body.extend(tokens[index : end + 1])
        index = end + 1
    flush()
    return slides, notes
