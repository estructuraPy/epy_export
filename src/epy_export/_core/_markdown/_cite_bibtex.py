"""A complete BibTeX reader for the citation engine.

``epy_export._core._files._bib`` reads just enough of a ``.bib`` file to
list its keys in a menu. Formatting a bibliography needs everything the
file says: every field, nested braces, ``@string`` macros, ``#``
concatenation and the author list split into names. This module reads
all of it and keeps the raw braces, because a brace is the author's way
of protecting a capital from the sentence-case conversion.
"""

from __future__ import annotations

import re
import unicodedata
from collections.abc import Mapping
from dataclasses import dataclass, field

__all__ = ["BibEntry", "BibName", "BibtexError", "clean", "parse_bibtex"]

_HEAD = re.compile(r"@\s*([A-Za-z]+)\s*([{(])")
_KEY = re.compile(r"\s*([^,\s={}()]+)\s*,")
_FIELD = re.compile(r"\s*([A-Za-z][A-Za-z0-9_:+-]*)\s*=\s*")
_NUMBER = re.compile(r"\d+")
_MACRO = re.compile(r"[A-Za-z][A-Za-z0-9_:+-]*")

_MONTHS = {
    name: full
    for name, full in zip(
        (
            "jan",
            "feb",
            "mar",
            "apr",
            "may",
            "jun",
            "jul",
            "aug",
            "sep",
            "oct",
            "nov",
            "dec",
        ),
        (
            "January",
            "February",
            "March",
            "April",
            "May",
            "June",
            "July",
            "August",
            "September",
            "October",
            "November",
            "December",
        ),
        strict=True,
    )
}

# TeX accent command -> Unicode combining mark (Unicode 15, chapter 7).
_ACCENTS = {
    "'": "\u0301",
    "`": "\u0300",
    "^": "\u0302",
    '"': "\u0308",
    "~": "\u0303",
    "=": "\u0304",
    ".": "\u0307",
    "c": "\u0327",
    "v": "\u030c",
    "u": "\u0306",
    "H": "\u030b",
    "r": "\u030a",
    "k": "\u0328",
}
_LETTERS = {
    "ss": "\u00df",
    "o": "\u00f8",
    "O": "\u00d8",
    "ae": "\u00e6",
    "AE": "\u00c6",
    "oe": "\u0153",
    "OE": "\u0152",
    "l": "\u0142",
    "L": "\u0141",
    "aa": "\u00e5",
    "AA": "\u00c5",
    "i": "\u0131",
}
_ACCENT_RE = re.compile(
    r"\\(?P<acc>['`^\"~=.])\s*\{?\\?(?P<base>[A-Za-z])\}?"
    r"|\\(?P<lacc>[cvuHrk])(?:\s*\{\\?(?P<lbase>[A-Za-z])\}|\s+(?P<lbase2>[A-Za-z]))"
)
_LETTER_RE = re.compile(
    r"\\(?P<name>ss|oe|OE|ae|AE|aa|AA|o|O|l|L|i)(?![A-Za-z])\s?"
)
_ESCAPED_RE = re.compile(r"\\([&%_$#{}])")


class BibtexError(ValueError):
    """A ``.bib`` source that cannot be read."""


@dataclass(frozen=True)
class BibName:
    """One person or organisation named in an ``author`` field.

    Attributes:
        family: The family name, with its particle (``van der``).
        given: The given names, as written.
        literal: True for an organisation written ``{Name}``; it has a
            family name and nothing else.
    """

    family: str
    given: str = ""
    literal: bool = False


@dataclass(frozen=True)
class BibEntry:
    """One bibliography entry.

    Attributes:
        key: The citation key.
        kind: The lower-case entry type (``article``, ``book``...).
        fields: Every field, lower-case name to raw value.
        authors: The ``author`` field split into names.
        editors: The ``editor`` field split into names.
    """

    key: str
    kind: str
    fields: Mapping[str, str] = field(default_factory=dict)
    authors: tuple[BibName, ...] = ()
    editors: tuple[BibName, ...] = ()


def _matching(text: str, start: int) -> int:
    """Return the index of the brace closing the one at ``start``.

    Raises:
        BibtexError: When the brace is never closed.
    """
    depth = 0
    for index in range(start, len(text)):
        char = text[index]
        if char == "\\":
            continue
        if char == "{" and text[index - 1] != "\\":
            depth += 1
        elif char == "}" and text[index - 1] != "\\":
            depth -= 1
            if depth == 0:
                return index
    raise BibtexError(f"unbalanced brace at offset {start}")


def _quoted(text: str, start: int) -> int:
    """Return the index of the quote closing the one at ``start``."""
    depth = 0
    for index in range(start + 1, len(text)):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif char == '"' and depth == 0:
            return index
    raise BibtexError(f"unterminated quote at offset {start}")


def _value(text: str, pos: int, strings: Mapping[str, str]) -> tuple[str, int]:
    """Read a field value (pieces joined by ``#``) from ``pos``."""
    parts: list[str] = []
    while True:
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos >= len(text):
            raise BibtexError("value expected, found end of text")
        char = text[pos]
        if char == "{":
            end = _matching(text, pos)
            parts.append(text[pos + 1 : end])
            pos = end + 1
        elif char == '"':
            end = _quoted(text, pos)
            parts.append(text[pos + 1 : end])
            pos = end + 1
        else:
            number = _NUMBER.match(text, pos)
            macro = _MACRO.match(text, pos)
            if number is not None:
                parts.append(number.group())
                pos = number.end()
            elif macro is not None:
                name = macro.group().lower()
                parts.append(strings.get(name, macro.group()))
                pos = macro.end()
            else:
                raise BibtexError(f"value expected at offset {pos}")
        while pos < len(text) and text[pos].isspace():
            pos += 1
        if pos < len(text) and text[pos] == "#":
            pos += 1
            continue
        return "".join(parts), pos


def _split_top(text: str, word: str) -> list[str]:
    """Split ``text`` on ``word`` outside braces."""
    pieces: list[str] = []
    depth = 0
    start = 0
    index = 0
    while index < len(text):
        char = text[index]
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
        elif depth == 0 and text.startswith(word, index):
            pieces.append(text[start:index])
            index += len(word)
            start = index
            continue
        index += 1
    pieces.append(text[start:])
    return [piece.strip() for piece in pieces if piece.strip()]


def _is_particle(word: str) -> bool:
    return word[:1].islower()


def _name(raw: str) -> BibName:
    """Read one name: ``Family, Given`` or ``Given Family``."""
    raw = " ".join(raw.split())
    if raw.startswith("{") and raw.endswith("}"):
        return BibName(raw[1:-1], literal=True)
    commas = _split_top(raw, ",")
    if len(commas) >= 2:
        return BibName(commas[0], ", ".join(commas[1:]))
    words = _split_top(raw, " ")
    if len(words) == 1:
        return BibName(words[0])
    # The family name starts at the first lower-case particle, else at
    # the last word.
    cut = len(words) - 1
    for index in range(1, len(words) - 1):
        if _is_particle(words[index]):
            cut = index
            break
    return BibName(" ".join(words[cut:]), " ".join(words[:cut]))


def _names(value: str) -> tuple[BibName, ...]:
    return tuple(_name(piece) for piece in _split_top(value, " and "))


def _entry(kind: str, body: str, strings: Mapping[str, str]) -> BibEntry:
    key = _KEY.match(body)
    if key is None:
        raise BibtexError(f"entry {kind!r} has no citation key")
    pos = key.end()
    fields: dict[str, str] = {}
    while True:
        match = _FIELD.match(body, pos)
        if match is None:
            break
        value, pos = _value(body, match.end(), strings)
        fields[match.group(1).lower()] = value.strip()
        while pos < len(body) and (body[pos].isspace() or body[pos] == ","):
            pos += 1
    return BibEntry(
        key=key.group(1),
        kind=kind,
        fields=fields,
        authors=_names(fields.get("author", "")),
        editors=_names(fields.get("editor", "")),
    )


def parse_bibtex(text: str) -> dict[str, BibEntry]:
    """Read every entry of a ``.bib`` text.

    Args:
        text: The contents of a BibTeX file.

    Returns:
        The entries by citation key, in file order. A key that appears
        twice keeps its first entry, as BibTeX itself does.

    Raises:
        BibtexError: Naming the offset of a brace or quote left open.
    """
    strings: dict[str, str] = dict(_MONTHS)
    entries: dict[str, BibEntry] = {}
    pos = 0
    while True:
        at = text.find("@", pos)
        if at < 0:
            break
        head = _HEAD.match(text, at)
        if head is None:
            pos = at + 1
            continue
        kind = head.group(1).lower()
        opener = head.group(2)
        if opener == "{":
            end = _matching(text, head.end() - 1)
        else:
            end = text.find(")", head.end())
            if end < 0:
                raise BibtexError(f"unclosed entry at offset {at}")
        body = text[head.end() : end]
        pos = end + 1
        if kind in {"comment", "preamble"}:
            continue
        if kind == "string":
            assign = _FIELD.match(body)
            if assign is not None:
                value, _ = _value(body, assign.end(), strings)
                strings[assign.group(1).lower()] = value
            continue
        entry = _entry(kind, body, strings)
        entries.setdefault(entry.key, entry)
    return entries


def clean(raw: str) -> str:
    """Turn a raw field into text: accents decoded, braces removed."""

    def accent(match: re.Match[str]) -> str:
        mark = match.group("acc") or match.group("lacc")
        base = (
            match.group("base")
            or match.group("lbase")
            or match.group("lbase2")
        )
        return unicodedata.normalize("NFC", base + _ACCENTS[mark])

    text = _ACCENT_RE.sub(accent, raw)
    text = _LETTER_RE.sub(lambda m: _LETTERS[m.group("name")], text)
    text = _ESCAPED_RE.sub(lambda m: m.group(1), text)
    text = text.replace("---", "\u2014").replace("--", "\u2013")
    text = text.replace("~", "\u00a0").replace("{", "").replace("}", "")
    return " ".join(text.split())
