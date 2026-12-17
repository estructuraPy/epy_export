"""Pandoc attribute blocks: ``{#id .class key=value}``.

Headings, fenced divs, bracketed spans, links, images, inline code and
fenced code all carry their id, classes and key-value pairs in the same
brace syntax. One reader and one writer keep the six places identical.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

__all__ = ["Attrs", "parse_attrs", "split_trailing_attrs"]


_ITEM = re.compile(
    r"""\s*(?:
        \#(?P<id>[^\s{}#=]+)
      | \.(?P<cls>[^\s{}#=]+)
      | (?P<key>[A-Za-z_][\w:.-]*)\s*=\s*
        (?:["'“”‘’](?P<qval>[^"'“”‘’]*)
           ["'“”‘’]
         |(?P<val>[^\s{}"']+))
    )""",
    re.VERBOSE,
)
_TRAILING = re.compile(r"\s*\{([^{}]*)\}\s*$")
_RAW = re.compile(r"^=(\w+)$")


@dataclass(frozen=True)
class Attrs:
    """The id, classes and pairs of one attribute block.

    Attributes:
        ident: The ``#id``, or an empty string.
        classes: The ``.class`` names, in order.
        pairs: The ``key=value`` pairs, in order.
        raw_format: The format of a ``{=html}`` raw marker, or ``""``.
    """

    ident: str = ""
    classes: tuple[str, ...] = ()
    pairs: tuple[tuple[str, str], ...] = ()
    raw_format: str = ""

    def as_token_attrs(self) -> dict[str, str | int | float]:
        """Return the attributes in markdown-it's ``token.attrs`` form."""
        out: dict[str, str | int | float] = {}
        if self.ident:
            out["id"] = self.ident
        if self.classes:
            out["class"] = " ".join(self.classes)
        out.update(self.pairs)
        return out


def parse_attrs(body: str) -> Attrs | None:
    """Read the inside of a ``{...}`` block.

    Args:
        body: The text between the braces.

    Returns:
        The attributes, or ``None`` when the text is not an attribute
        list (so a stray brace in prose stays prose).
    """
    text = body.strip()
    raw = _RAW.match(text)
    if raw is not None:
        return Attrs(raw_format=raw.group(1))
    ident = ""
    classes: list[str] = []
    pairs: list[tuple[str, str]] = []
    pos = 0
    while pos < len(text):
        match = _ITEM.match(text, pos)
        if match is None or match.end() == pos:
            return None
        pos = match.end()
        if match.group("id") is not None:
            ident = match.group("id")
        elif match.group("cls") is not None:
            classes.append(match.group("cls"))
        else:
            value = match.group("qval")
            if value is None:
                value = match.group("val")
            pairs.append((match.group("key"), value))
    return Attrs(ident, tuple(classes), tuple(pairs))


def split_trailing_attrs(text: str) -> tuple[str, Attrs | None]:
    """Split a trailing ``{...}`` block off ``text``.

    Returns:
        The text without the block and the parsed attributes; the text
        unchanged and ``None`` when there is no valid trailing block.
    """
    match = _TRAILING.search(text)
    if match is None:
        return text, None
    attrs = parse_attrs(match.group(1))
    if attrs is None:
        return text, None
    return text[: match.start()], attrs
