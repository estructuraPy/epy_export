"""Write citations and a bibliography from BibTeX entries and a style.

This is the replacement of Pandoc's citeproc for the Markdown renderer,
and it is deliberately smaller: it formats from the declared style data
(``markdown_citation_styles.epyson``), it does not run CSL files. What
that costs is spelled out in that file's ``audit_notes``.

The flow mirrors citeproc's: every citation of the document is
*registered* first (so numbers follow the order of first citation and
two works by the same author in the same year get ``a`` / ``b``), then
each citation is *written*, then the bibliography lists the cited
entries.
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from epy_export._core._markdown_writers._cite_bibtex import (
    BibEntry,
    BibName,
    clean,
)
from epy_export._core._markdown_writers._cite_style import load_styles

__all__ = [
    "Bibliography",
    "BibliographyRow",
    "CitationItem",
    "Run",
    "runs_text",
]

_PLACEHOLDER = re.compile(r"\{(\$)?([a-z_]+)(?:\|([a-z]+))?\}")
_DOI_PREFIX = re.compile(r"^https?://(?:dx\.)?doi\.org/", re.IGNORECASE)
_SMALL_AFTER_COLON = re.compile(r"[:?!]\s+$")
_COMMA_ENDINGS = (",", ",\u201d")


@dataclass(frozen=True)
class Run:
    """A piece of formatted text.

    Attributes:
        text: The characters.
        italic: Whether it is emphasised.
        bold: Whether it is strong.
        sup: Whether it is superscript.
        href: A link target, or ``None``.
    """

    text: str
    italic: bool = False
    bold: bool = False
    sup: bool = False
    href: str | None = None


@dataclass(frozen=True)
class CitationItem:
    """One cited work inside a citation.

    Attributes:
        key: The citation key.
        prefix: Text before the key (``see``).
        suffix: Text after the key (``p. 3``), locator included.
        suppress_author: True for ``-@key``.
    """

    key: str
    prefix: str = ""
    suffix: str = ""
    suppress_author: bool = False


@dataclass(frozen=True)
class BibliographyRow:
    """One line of the bibliography.

    Attributes:
        key: The citation key.
        label: The number or marker in the margin; empty when the
            style has none.
        runs: The formatted entry.
    """

    key: str
    label: str
    runs: tuple[Run, ...]


def runs_text(runs: Iterable[Run]) -> str:
    """Return the plain text of ``runs``."""
    return "".join(run.text for run in runs)


def _initials(given: str, mode: str) -> str:
    """Abbreviate ``given`` names according to ``mode``."""
    if mode == "full":
        return given
    letters: list[str] = []
    for word in given.replace(".", ". ").split():
        pieces = [p for p in word.split("-") if p]
        marks = [p[0].upper() for p in pieces if p[0].isalpha()]
        if marks:
            letters.append("-".join(marks))
    if mode == "initials":
        return " ".join(f"{x.replace('-', '.-')}." for x in letters)
    if mode == "initials_tight":
        return "".join(f"{x.replace('-', '.-')}." for x in letters)
    return "".join(x.replace("-", "") for x in letters)


def _person(name: BibName, mode: str, inverted: bool, sep: str) -> str:
    family = clean(name.family)
    if name.literal or not name.given:
        return family
    given = _initials(clean(name.given), mode)
    return f"{family}{sep}{given}" if inverted else f"{given} {family}"


def _sentence_case(raw: str) -> str:
    """Lower the capitals of a title-case title, keeping protected words.

    A word the author wrapped in braces, an acronym, a word with a
    capital inside, the first word and the first word after a colon keep
    their capitals.
    """
    out: list[str] = []
    depth = 0
    first = True
    after_colon = False
    for chunk in re.split(r"(\s+)", raw):
        if not chunk or chunk.isspace():
            out.append(chunk)
            continue
        protected = depth > 0 or "{" in chunk
        depth += chunk.count("{") - chunk.count("}")
        word = chunk
        letters = "".join(c for c in word if c.isalpha())
        keep = (
            protected
            or first
            or after_colon
            or (len(letters) > 1 and letters.isupper())
            or any(c.isupper() for c in word[1:])
        )
        out.append(word if keep else word.lower())
        first = False
        after_colon = bool(_SMALL_AFTER_COLON.search(chunk + " "))
    return "".join(out)


def _ordinal(number: str, suffixes: Sequence[str]) -> str:
    """Write ``2`` as ``2nd``; a non-numeric edition is returned as is."""
    if not number.isdigit():
        return number
    value = int(number)
    if suffixes[0] == "" and suffixes[1] == "":
        return f"{value}.ª"
    last = value % 10
    if 11 <= value % 100 <= 13 or last > 3:
        return f"{value}{suffixes[0]}"
    return f"{value}{suffixes[last]}"


def _follows(first: int | None, second: int | None) -> bool:
    """Whether ``second`` is the citation number right after ``first``."""
    return first is not None and second is not None and second == first + 1


def _merge(runs: list[Run]) -> tuple[Run, ...]:
    """Join neighbouring runs that look the same, tidy the punctuation."""
    merged: list[Run] = []
    for run in runs:
        text = run.text
        if merged:
            before = merged[-1].text
            doubled = text.startswith(".") and before.endswith((".", "?", "!"))
            after_comma = text.startswith(",") and before.rstrip().endswith(
                _COMMA_ENDINGS
            )
            if text.startswith(".") and before.rstrip().endswith(",\u201d"):
                # The title's closing comma gives way to the full stop.
                prev = merged.pop()
                closed = prev.text.rstrip()[:-2] + ".\u201d"
                merged.append(
                    Run(closed, prev.italic, prev.bold, prev.sup, prev.href)
                )
                text = text[1:]
            elif doubled or after_comma:
                text = text[1:]
                if before.endswith(" "):
                    text = text.lstrip()
            if not text:
                continue
        run = Run(text, run.italic, run.bold, run.sup, run.href)
        if (
            merged
            and merged[-1].italic == run.italic
            and merged[-1].bold == run.bold
            and merged[-1].sup == run.sup
            and merged[-1].href == run.href
        ):
            prev = merged.pop()
            run = Run(
                prev.text + run.text, run.italic, run.bold, run.sup, run.href
            )
        merged.append(run)
    return tuple(
        Run(
            re.sub(r"(?<!\.)\.\.(?!\.)", ".", run.text),
            run.italic,
            run.bold,
            run.sup,
            run.href,
        )
        for run in merged
    )


class Bibliography:
    """The citations of one document, written in one style.

    Args:
        entries: The ``.bib`` entries by key.
        style_name: A short style name (``ieee``, ``apa``...).
        lang: The document language; selects the locale terms.
    """

    def __init__(
        self, entries: Mapping[str, BibEntry], style_name: str, lang: str
    ) -> None:
        """Bind the entries to one declared style and one language."""
        styles = load_styles()
        self._styles = styles
        self._entries = entries
        self._style: Mapping[str, Any] = styles.style(style_name)
        self._terms = styles.terms(lang)
        self._cited: list[str] = []
        self._suffix: dict[str, str] = {}

    @property
    def kind(self) -> str:
        """The style family: ``numeric``, ``author-date`` or ``author``."""
        return str(self._style["kind"])

    @property
    def hanging(self) -> bool:
        """Whether the style indents the second line of each entry."""
        return bool(self._style["hanging"])

    # -- registration ------------------------------------------------

    def register(self, keys: Iterable[str]) -> None:
        """Record that ``keys`` are cited, in document order."""
        for key in keys:
            if key in self._entries and key not in self._cited:
                self._cited.append(key)
        self._suffix = self._year_suffixes()

    def _year(self, entry: BibEntry) -> str:
        year = entry.fields.get("year", "")
        if not year:
            date = entry.fields.get("date", "")
            year = date[:4] if date[:4].isdigit() else ""
        return clean(year)

    def _year_suffixes(self) -> dict[str, str]:
        if self.kind == "numeric":
            return {}
        groups: dict[tuple[str, str], list[str]] = {}
        for key in self._cited:
            entry = self._entries[key]
            ident = (self._cite_names(entry), self._year(entry))
            groups.setdefault(ident, []).append(key)
        suffixes: dict[str, str] = {}
        for ident, keys in groups.items():
            if len(keys) < 2 or not ident[1]:
                continue
            ordered = sorted(
                keys,
                key=lambda k: clean(
                    self._entries[k].fields.get("title", "")
                ).casefold(),
            )
            for index, key in enumerate(ordered):
                suffixes[key] = chr(ord("a") + index)
        return suffixes

    def number(self, key: str) -> int:
        """Return the citation number of ``key`` (1-based)."""
        return self._cited.index(key) + 1

    # -- names --------------------------------------------------------

    def _cite_names(self, entry: BibEntry) -> str:
        rules: Mapping[str, Any] = self._style["cite"]
        names = entry.authors or entry.editors
        if not names:
            return clean(entry.fields.get("title", entry.key))
        families = [clean(n.family) for n in names]
        if len(families) >= rules.get("et_al_min", 99):
            return f"{families[0]} {self._terms['et_al']}"
        if len(families) == 1:
            return families[0]
        and_word = rules.get("names_and", f" {self._terms['and']} ")
        if " and " in and_word and self._terms["and"] != "and":
            and_word = and_word.replace("and", self._terms["and"])
        if len(families) == 2:
            return f"{families[0]}{and_word}{families[1]}"
        return ", ".join(families[:-1]) + f",{and_word}{families[-1]}"

    def _authors(self, entry: BibEntry) -> str:
        rules: Mapping[str, Any] = self._style["names"]
        names = entry.authors or entry.editors
        if not names:
            return ""
        mode = rules["given"]
        inv_sep = rules["inverted_sep"]

        def render(index: int) -> str:
            order = rules["first" if index == 0 else "rest"]
            return _person(
                names[index], mode, order == "family_given", inv_sep
            )

        count = len(names)
        and_word = self._terms["and"]
        if count >= rules["et_al_min"]:
            used = [render(i) for i in range(rules["et_al_use"])]
            return f"{rules['sep'].join(used)} {self._terms['et_al']}"
        parts = [render(i) for i in range(count)]
        if count == 1:
            return parts[0]
        link2 = rules["and2"] if count == 2 else rules["andn"]
        link = link2.replace("and", and_word) if "and" in link2 else link2
        return rules["sep"].join(parts[:-1]) + link + parts[-1]

    # -- citations ----------------------------------------------------

    def cite(
        self, items: Sequence[CitationItem], *, in_text: bool = False
    ) -> tuple[Run, ...]:
        """Write one citation.

        Args:
            items: The works cited together.
            in_text: True for ``@key`` (the author is part of the
                sentence), False for ``[@key]``.

        Returns:
            The runs of the citation, brackets included.
        """
        if self.kind == "numeric":
            return self._cite_numeric(items)
        return self._cite_author(items, in_text)

    @staticmethod
    def _missing(item: CitationItem) -> str:
        return f"{item.key}?"

    def _cite_numeric(self, items: Sequence[CitationItem]) -> tuple[Run, ...]:
        rules: Mapping[str, Any] = self._style["cite"]
        sep = self._style["locator_sep"]
        sup = bool(self._style["sup"])
        italic = bool(rules.get("italic", False))
        left, right = rules["wrap"]
        texts: list[tuple[str, int | None]] = []
        for item in items:
            if item.key not in self._entries:
                texts.append((self._missing(item), None))
                continue
            number = self.number(item.key)
            text = str(number)
            if item.prefix:
                text = f"{item.prefix} {text}"
            if item.suffix:
                text = f"{text}{sep}{item.suffix}"
            texts.append((text, number if not item.suffix else None))
        if self._style["collapse"]:
            texts = self._collapse(texts)
        if rules["each_wrap"]:
            body = rules["sep"].join(f"{left}{t}{right}" for t, _ in texts)
        else:
            body = f"{left}{rules['sep'].join(t for t, _ in texts)}{right}"
        return (Run(body, italic=italic, sup=sup),)

    @staticmethod
    def _collapse(
        texts: list[tuple[str, int | None]],
    ) -> list[tuple[str, int | None]]:
        """Join runs of three or more consecutive numbers as ``a–b``."""
        out: list[tuple[str, int | None]] = []
        index = 0
        while index < len(texts):
            end = index
            while end + 1 < len(texts) and _follows(
                texts[end][1], texts[end + 1][1]
            ):
                end += 1
            if end - index >= 2:
                out.append((f"{texts[index][0]}\u2013{texts[end][0]}", None))
            else:
                out.extend(texts[index : end + 1])
            index = end + 1
        return out

    def _cite_author(
        self, items: Sequence[CitationItem], in_text: bool
    ) -> tuple[Run, ...]:
        rules: Mapping[str, Any] = self._style["cite"]
        sep = self._style["locator_sep"]
        left, right = rules["wrap"]
        shows_year = self.kind == "author-date"
        pieces: list[str] = []
        for item in items:
            entry = self._entries.get(item.key)
            if entry is None:
                pieces.append(self._missing(item))
                continue
            names = self._cite_names(entry)
            year = self._year(entry) + self._suffix.get(item.key, "")
            if in_text and len(items) == 1 and not item.suppress_author:
                text = names
                if shows_year and year:
                    text = f"{names} {left}{year}"
                    if item.suffix:
                        text += f"{sep}{item.suffix}"
                    return (Run(text + right),)
                if item.suffix:
                    text += f" {left}{item.suffix}{right}"
                return (Run(text),)
            parts: list[str] = []
            if not item.suppress_author:
                parts.append(names)
            if shows_year and year:
                if parts:
                    parts[0] = f"{parts[0]}{rules['year_sep']}{year}"
                else:
                    parts.append(year)
            text = "".join(parts)
            if item.suffix:
                text = f"{text}{sep}{item.suffix}"
            if item.prefix:
                text = f"{item.prefix} {text}"
            pieces.append(text)
        return (Run(f"{left}{rules['group_sep'].join(pieces)}{right}"),)

    # -- bibliography ---------------------------------------------------

    def rows(self) -> tuple[BibliographyRow, ...]:
        """Return the bibliography: the cited entries, in style order."""
        keys = list(self._cited)
        if self.kind != "numeric":
            keys.sort(key=self._sort_key)
        rows: list[BibliographyRow] = []
        for key in keys:
            label = ""
            if self.kind == "numeric":
                label = str(self._style["label"]).replace(
                    "{n}", str(self.number(key))
                )
            rows.append(
                BibliographyRow(key, label, self._format(self._entries[key]))
            )
        return tuple(rows)

    def _sort_key(self, key: str) -> tuple[str, str, str]:
        entry = self._entries[key]
        names = entry.authors or entry.editors
        author = (
            " ".join(clean(n.family) + " " + clean(n.given) for n in names)
            if names
            else clean(entry.fields.get("title", key))
        )
        return (
            author.casefold(),
            self._year(entry),
            clean(entry.fields.get("title", "")).casefold(),
        )

    def _first(self, entry: BibEntry, names: Sequence[str]) -> str:
        for name in names:
            if entry.fields.get(name):
                return entry.fields[name]
        return ""

    def _values(self, entry: BibEntry) -> dict[str, str]:
        """Collect the text each template placeholder stands for."""
        styles = self._styles
        title_raw = entry.fields.get("title", "")
        if self._style["title_case"] == "sentence":
            title_raw = _sentence_case(title_raw)
        publisher = clean(self._first(entry, styles.field_names("publisher")))
        place = clean(self._first(entry, styles.field_names("place")))
        place_sep = self._style["place_sep"]
        both = f"{place}{place_sep}{publisher}" if place and publisher else ""
        edition = entry.fields.get("edition", "")
        year = self._year(entry)
        if year:
            year += self._suffix.get(entry.key, "")
        doi = _DOI_PREFIX.sub("", clean(entry.fields.get("doi", "")))
        return {
            "authors": self._authors(entry),
            "title": clean(title_raw),
            "container": clean(
                self._first(entry, styles.field_names("container"))
            ),
            "volume": clean(entry.fields.get("volume", "")),
            "number": clean(entry.fields.get("number", "")),
            "pages": clean(entry.fields.get("pages", "")),
            "year": year,
            "publisher": publisher,
            "place": place,
            "place_publisher": both or publisher or place,
            "edition": _ordinal(
                clean(edition), self._terms["ordinal_suffixes"]
            )
            if edition
            else "",
            "doi": doi,
            "url": clean(entry.fields.get("url", "")),
        }

    def _format(self, entry: BibEntry) -> tuple[Run, ...]:
        shape = self._styles.kind_of(entry.kind)
        values = self._values(entry)
        runs: list[Run] = []
        for part in self._style[shape]:
            runs.extend(self._expand(part, values))
        return _merge(runs)

    def _expand(self, part: str, values: Mapping[str, str]) -> list[Run]:
        """Expand one template part; an empty field drops the whole part."""
        out: list[Run] = []
        last = 0
        for match in _PLACEHOLDER.finditer(part):
            is_term, name, modifier = match.groups()
            if match.start() > last:
                out.append(Run(part[last : match.start()]))
            last = match.end()
            if is_term:
                text = str(self._terms[name])
                out.append(
                    Run(text.capitalize() if modifier == "cap" else text)
                )
                continue
            value = values[name]
            if not value:
                return []
            out.append(self._field_run(name, value, modifier))
        if last < len(part):
            out.append(Run(part[last:]))
        return out

    @staticmethod
    def _field_run(name: str, value: str, modifier: str | None) -> Run:
        if name == "pages":
            value = value.replace("–", "–")
        if modifier == "i":
            return Run(value, italic=True)
        if modifier == "b":
            return Run(value, bold=True)
        if modifier == "doi":
            return Run(value, href=f"https://doi.org/{value}")
        if modifier == "doiurl":
            url = f"https://doi.org/{value}"
            return Run(url, href=url)
        if modifier == "url":
            return Run(value, href=value)
        return Run(value)
