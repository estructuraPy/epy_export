r"""Inline rules of the Pandoc dialect that markdown-it does not have.

Four things are recognised here, each one registered on the inline
ruler by :func:`install`:

* TeX math, in all four spellings Pandoc reads (``$x$``, ``$$x$$``,
  ``\\(x\\)`` and ``\\[x\\]``).
* Bracketed spans, ``[text]{.class #id}``.
* Subscript ``~x~`` and superscript ``^x^``.
* Citations, ``[@key, p. 3; @other]`` and the in-text ``@key``.
"""

from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_inline import StateInline

from epy_export._core._markdown_writers._html_attrs import parse_attrs

__all__ = ["install", "parse_cite_items"]

_KEY = re.compile(r"[A-Za-z0-9_](?:[A-Za-z0-9_:.#$%&+?<>~/-]*[A-Za-z0-9_])?")
_CITE_IN_SEGMENT = re.compile(
    r"(?<![A-Za-z0-9_])(?P<neg>-)?@(?P<key>" + _KEY.pattern + ")"
)


def _find_close(src: str, token: str, start: int, limit: int) -> int:
    """Find ``token`` from ``start``, skipping backslash-escaped ones."""
    index = start
    while True:
        found = src.find(token, index, limit)
        if found < 0:
            return -1
        if found > start and src[found - 1] == "\\":
            index = found + len(token)
            continue
        return found


def _math(state: StateInline, silent: bool) -> bool:
    r"""Read ``$..$``, ``$$..$$``, ``\(..\)`` and ``\[..\]``."""
    src = state.src
    pos = state.pos
    limit = state.posMax
    char = src[pos]
    display = False
    if char == "\\":
        following = src[pos + 1 : pos + 2]
        if following == "(":
            close = src.find("\\)", pos + 2, limit)
        elif following == "[":
            close = src.find("\\]", pos + 2, limit)
            display = True
        else:
            return False
        if close < 0:
            return False
        content = src[pos + 2 : close]
        end = close + 2
    elif char == "$" and src.startswith("$$", pos):
        close = _find_close(src, "$$", pos + 2, limit)
        if close < 0 or close == pos + 2:
            return False
        content = src[pos + 2 : close]
        end = close + 2
        display = True
    elif char == "$":
        if pos + 1 >= limit or src[pos + 1].isspace():
            return False
        index = pos + 1
        while True:
            close = _find_close(src, "$", index, limit)
            if close < 0:
                return False
            before = src[close - 1]
            after = src[close + 1 : close + 2]
            if before.isspace() or after.isdigit():
                index = close + 1
                continue
            break
        content = src[pos + 1 : close]
        end = close + 1
    else:
        return False
    if not silent:
        token = state.push("math_display" if display else "math_inline", "", 0)
        token.content = content
        token.markup = "$$" if display else "$"
    state.pos = end
    return True


def _span(state: StateInline, silent: bool) -> bool:
    """Read a bracketed span ``[text]{.class}``."""
    src = state.src
    pos = state.pos
    if src[pos] != "[" or src[pos + 1 : pos + 2] in {"^", "@"}:
        return False
    label_end = state.md.helpers.parseLinkLabel(state, pos, False)
    if label_end < 0 or src[label_end + 1 : label_end + 2] != "{":
        return False
    close = src.find("}", label_end + 2, state.posMax)
    if close < 0:
        return False
    attrs = parse_attrs(src[label_end + 2 : close])
    if attrs is None or attrs.raw_format:
        return False
    if silent:
        # Step over the bracket only: a link label that holds a span
        # then counts it as one more nesting level, as Pandoc does.
        state.pos = pos + 1
        return True
    opened = state.push("span_open", "span", 1)
    opened.attrs = attrs.as_token_attrs()
    old_max = state.posMax
    state.pos = pos + 1
    state.posMax = label_end
    state.md.inline.tokenize(state)
    state.posMax = old_max
    state.push("span_close", "span", -1)
    state.pos = close + 1
    return True


def _script(state: StateInline, silent: bool) -> bool:
    """Read subscript ``~x~`` and superscript ``^x^`` (no spaces inside)."""
    src = state.src
    pos = state.pos
    char = src[pos]
    if char not in "~^":
        return False
    if (char == "~" and src[pos + 1 : pos + 2] == "~") or (
        char == "^" and src[pos + 1 : pos + 2] == "["
    ):
        return False
    index = pos + 1
    while index < state.posMax and src[index] != char:
        if src[index].isspace() and src[index - 1] != "\\":
            return False
        index += 1
    if index >= state.posMax or index == pos + 1:
        return False
    if not silent:
        tag = "sub" if char == "~" else "sup"
        state.push(f"script_{tag}_open", tag, 1)
        text = state.push("text", "", 0)
        text.content = src[pos + 1 : index].replace("\\ ", " ")
        state.push(f"script_{tag}_close", tag, -1)
    state.pos = index + 1
    return True


def parse_cite_items(inner: str) -> list[dict[str, str | bool]] | None:
    """Read the inside of ``[...]`` as citations.

    Args:
        inner: The text between the brackets.

    Returns:
        One mapping per cited key (``key``, ``prefix``, ``suffix``,
        ``suppress``), or ``None`` when a segment cites nothing.
    """
    items: list[dict[str, str | bool]] = []
    for segment in inner.split(";"):
        found = _CITE_IN_SEGMENT.search(segment)
        if found is None:
            return None
        suffix = segment[found.end() :].strip()
        if suffix.startswith(","):
            suffix = suffix[1:].strip()
        items.append(
            {
                "key": found.group("key"),
                "prefix": segment[: found.start()].strip(),
                "suffix": suffix,
                "suppress": found.group("neg") is not None,
            }
        )
    return items


def _cite(state: StateInline, silent: bool) -> bool:
    """Read ``[@key; @other, p. 3]`` and the in-text ``@key``."""
    src = state.src
    pos = state.pos
    char = src[pos]
    if char == "[":
        label_end = state.md.helpers.parseLinkLabel(state, pos, False)
        if label_end < 0 or "@" not in src[pos + 1 : label_end]:
            return False
        if src[label_end + 1 : label_end + 2] in {"(", "{"}:
            return False
        items = parse_cite_items(src[pos + 1 : label_end])
        if items is None:
            return False
        end = label_end + 1
        in_text = False
    elif char == "@":
        if pos > 0 and (src[pos - 1].isalnum() or src[pos - 1] == "_"):
            return False
        found = _KEY.match(src, pos + 1)
        if found is None:
            return False
        items = [
            {
                "key": found.group(),
                "prefix": "",
                "suffix": "",
                "suppress": False,
            }
        ]
        end = found.end()
        in_text = True
    else:
        return False
    if not silent:
        token = state.push("cite", "", 0)
        token.content = src[pos:end]
        token.meta = {"items": items, "in_text": in_text}
    state.pos = end
    return True


def install(md: MarkdownIt) -> None:
    """Register the inline rules on ``md``."""
    md.inline.ruler.before("escape", "tex_math", _math)
    md.inline.ruler.before("link", "bracketed_span", _span)
    md.inline.ruler.before("link", "citation", _cite)
    md.inline.ruler.after("strikethrough", "script", _script)
