"""Print a long paginated document in chunks and join them into one PDF.

A browser paginator holds the whole document in memory, so a book does not
finish in one pass. The document is cut before level-1 headings, where the
layout starts a new page anyway; its numbers, cross-references and indexes are
already resolved in the HTML, so only what depends on pagination is carried
from chunk to chunk: the page offset, the total, the footnote and heading
counters, and the links whose target is in another chunk.

Each chunk after the first is printed behind one or two blank pages, dropped
when joining: its first page is then not the ``:first`` page of its print and
keeps the left or right side it has in the whole document.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import quote, unquote

from epy_export._core._pdf_stamps import _pymupdf, _save

__all__ = [
    "Chunk",
    "ChunkedDocument",
    "join_chunks",
    "seed_counters_js",
    "split_document",
]

#: Links between chunks are printed as web links to this host, which does not
#: exist, and turned back into page links when joining.
_LINK_BASE = "https://epy.invalid/"
_STYLE = re.compile(r"<style\b[^>]*>.*?</style>", re.IGNORECASE | re.DOTALL)
_HREF = re.compile(r'(<a\b[^>]*?\shref=")#([^"]*)("[^>]*>)', re.IGNORECASE)
#: A paginator takes its breaks from the style sheets, not from a style
#: attribute.
#: A section may begin on the page before the one its heading is printed on;
#: what links to it must land on the heading.
_SECTION_ID = re.compile(
    r'<section id="([^"]*)"([^>]*)>(\s*)<h([1-6])\b(?![^>]*\sid=)'
)
_BLANK = "<div>&#160;</div>"
_BROKEN_BLANK = '<div class="epy-blank">&#160;</div>'
#: The last blank page is ended by the break before the part's first heading:
#: a second break there would add a page.
_PART_RULES = (
    "<style>.epy-blank { break-after: page; } "
    ".epy-part > h1 { break-before: page; }</style>\n"
)


@dataclass(frozen=True)
class Chunk:
    """A run of top-level sections printed on its own.

    Attributes:
        body: Its markup, without style blocks.
        notes: Footnotes referenced before it.
        headings: Numbered level-1 headings before it.
    """

    body: str
    notes: int
    headings: int


@dataclass(frozen=True)
class ChunkedDocument:
    """A document cut into chunks.

    Attributes:
        chunks: The chunks, in document order.
        referenced: The ids the document links to.
        outline: ``(level, title, id)`` of every heading with an id.
    """

    head: str
    tail: str
    notes_section: str
    chunks: tuple[Chunk, ...]
    referenced: frozenset[str]
    outline: tuple[tuple[int, str, str], ...]

    def html(self, index: int, offset: int) -> tuple[str, int]:
        """Return the page to print for chunk ``index`` and its blank pages.

        Args:
            index: Chunk to print.
            offset: Pages of the document before it.

        Returns:
            The HTML, and how many leading pages to drop when joining.
        """
        chunk = self.chunks[index]
        blanks = 0 if index == 0 else (1 if offset % 2 else 2)
        anchored = self.referenced | {ident for _, _, ident in self.outline}
        here = set(re.findall(r'\sid="([^"]*)"', chunk.body))
        # Qt records as a destination only what a link of the page points at.
        creators = "".join(
            f'<a href="#{ident}" aria-hidden="true"></a>'
            for ident in sorted(anchored & here)
        )
        body = chunk.body
        # The paginator reads the notes from their section: it is needed in
        # every chunk that refers to one.
        if 'class="footnote-ref"' in body:
            body += self.notes_section
        body = _HREF.sub(_between_chunks, body)
        head, lead = self.head, ""
        if blanks:
            head = _into_head(head, _PART_RULES)
            body = body.replace('class="level1', 'class="epy-part level1', 1)
            lead = _BROKEN_BLANK * (blanks - 1) + _BLANK
        if chunk.headings:
            # On the first section: a paginator drops what resets a counter
            # on the body, which it rebuilds page by page.
            head = _into_head(
                head,
                "<style>.epy-part { counter-reset: epy-h1 "
                f"{chunk.headings}; }}</style>\n",
            )
        return head + lead + body + creators + self.tail, blanks


def _into_head(head: str, markup: str) -> str:
    """Add ``markup`` at the end of the head.

    Only the last closing tag is the head's: the scripts inlined there may
    hold the same text.
    """
    at = head.rfind("</head>")
    return head[:at] + markup + head[at:]


def _between_chunks(found: re.Match[str]) -> str:
    """Point a link at the stand-in host; a footnote mark stays as it is."""
    if "footnote-ref" in found[0]:
        return found[0]
    return f"{found[1]}{_LINK_BASE}{quote(unquote(found[2]))}{found[3]}"


class _Outliner(HTMLParser):
    """Find the cut points, the footnotes section and the headings."""

    def __init__(self, text: str) -> None:
        super().__init__(convert_charrefs=True)
        self._starts = [0]
        for line in text.split("\n"):
            self._starts.append(self._starts[-1] + len(line) + 1)
        self._depth = 0
        self.cuts: list[int] = []
        self.notes_at: int | None = None
        self.headings: list[tuple[int, str, str, int]] = []
        self.numbered: list[int] = []
        self._section_id = ""
        self._open: tuple[int, str, list[str], int] | None = None
        self.feed(text)

    def _offset(self) -> int:
        line, column = self.getpos()
        return self._starts[line - 1] + column

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        found = {key: value or "" for key, value in attrs}
        classes = found.get("class", "").split()
        if tag == "section":
            if self._depth == 0 and "level1" in classes:
                self.cuts.append(self._offset())
            if "footnotes" in classes:
                self.notes_at = self._offset()
            self._section_id = found.get("id", "")
        if tag in ("section", "div"):
            self._depth += 1
        if re.fullmatch("h[1-6]", tag):
            level = int(tag[1])
            ident = found.get("id") or self._section_id
            if level == 1 and "unnumbered" not in classes:
                self.numbered.append(self._offset())
            self._open = (level, ident, [], self._offset())

    def handle_endtag(self, tag: str) -> None:
        if tag in ("section", "div"):
            self._depth -= 1
        if self._open is not None and tag == f"h{self._open[0]}":
            level, ident, words, at = self._open
            title = " ".join("".join(words).split())
            if ident and title:
                self.headings.append((level, title, ident, at))
            self._open = None
            self._section_id = ""

    def handle_data(self, data: str) -> None:
        if self._open is not None:
            self._open[2].append(data)


def split_document(document: str, *, target_chars: int) -> ChunkedDocument:
    """Cut ``document`` before top-level level-1 sections.

    Sections are gathered into a chunk until it reaches ``target_chars``; a
    section is never cut, and a short document is one chunk.

    Args:
        document: A complete page whose content sits in ``<main>``.
        target_chars: Size a chunk is filled up to.

    Returns:
        The document in chunks.

    Raises:
        ValueError: When the page has no ``<main>`` element.
    """
    opening = re.search(r"<main\b[^>]*>", document)
    closing = document.rfind("</main>")
    if opening is None or closing < 0:
        raise ValueError("the document has no <main> element to split")
    head, inner = document[: opening.end()], document[opening.end() : closing]
    styles = _STYLE.findall(inner)
    inner = _SECTION_ID.sub(
        r'<section\2>\3<h\4 id="\1"', _STYLE.sub("", inner)
    )
    head = _into_head(head, "".join(styles))

    found = _Outliner(inner)
    notes_section = ""
    if found.notes_at is not None:
        end = inner.index("</section>", found.notes_at) + len("</section>")
        notes_section = inner[found.notes_at : end]
        inner = inner[: found.notes_at] + inner[end:]
        found = _Outliner(inner)

    edges = [0]
    # The text ahead of the first heading stays with it.
    for index in range(1, len(found.cuts)):
        following = [*found.cuts, len(inner)][index + 1]
        if following - edges[-1] > target_chars:
            edges.append(found.cuts[index])
    edges.append(len(inner))
    chunks = tuple(
        Chunk(
            body=inner[start:end],
            notes=inner[:start].count('class="footnote-ref"'),
            headings=sum(1 for at in found.numbered if at < start),
        )
        for start, end in zip(edges, edges[1:], strict=False)
    )
    return ChunkedDocument(
        head=head,
        tail=document[closing:],
        notes_section=notes_section,
        chunks=chunks,
        referenced=frozenset(
            unquote(name) for name in re.findall(r'href="#([^"]+)"', inner)
        ),
        outline=tuple(
            (level, title, ident) for level, title, ident, _ in found.headings
        ),
    )


def seed_counters_js(offset: int, total: int, notes: int) -> str:
    """Return the script that numbers a paginated chunk within its document.

    Args:
        offset: Value of the page counter before the first printed page.
        total: Pages of the whole document.
        notes: Footnotes before the chunk.

    Returns:
        JavaScript to run on the paginated page, before printing.
    """
    return (
        "(function () { var style = document.createElement('style');"
        " style.textContent = '.pagedjs_pages { counter-reset: pages "
        f"{total} page {offset} footnote {notes}"
        f" footnote-marker {notes} epy-h1"
        " !important; }'; document.head.appendChild(style);"
        " return true; })()"
    )


def join_chunks(
    parts: Sequence[tuple[Path, int]],
    out_path: Path,
    outline: Sequence[tuple[int, str, str]] = (),
) -> dict[str, int]:
    """Join printed chunks into ``out_path``, with links and bookmarks.

    Args:
        parts: Each chunk's PDF and the leading pages to drop from it.
        out_path: Where the joined PDF is written.
        outline: ``(level, title, id)`` of the headings to bookmark.

    Returns:
        ``anchor id -> 1-based page`` in the joined document.
    """
    pymupdf = _pymupdf()
    anchors: dict[str, tuple[int, float, float]] = {}
    links: list[tuple[int, dict]] = []
    joined = pymupdf.open()
    for path, blanks in parts:
        with pymupdf.open(str(path)) as part:
            offset = len(joined) - blanks
            for name, dest in part.resolve_names().items():
                number = int(dest["page"])
                if number < 0:
                    continue
                height = part[number].rect.height
                x, y = dest.get("to", (0.0, height))
                anchors[unquote(name.lstrip("/"))] = (
                    number + offset,
                    x,
                    height - y,
                )
            for number in range(blanks, len(part)):
                for link in part[number].get_links():
                    links.append((number + offset, link))
            joined.insert_pdf(part, from_page=blanks, links=False)
    for number, link in links:
        uri = link.get("uri", "")
        if uri.startswith(_LINK_BASE):
            name = unquote(uri[len(_LINK_BASE) :])
        else:
            name = unquote(str(link.get("nameddest", "")))
        if name in anchors:
            page, x, y = anchors[name]
            joined[number].insert_link(
                {
                    "kind": pymupdf.LINK_GOTO,
                    "from": link["from"],
                    "page": page,
                    "to": pymupdf.Point(x, y),
                }
            )
        elif uri and not uri.startswith(_LINK_BASE):
            joined[number].insert_link(
                {"kind": pymupdf.LINK_URI, "from": link["from"], "uri": uri}
            )
    toc: list[list[object]] = []
    depth = 0
    for level, title, ident in outline:
        if ident in anchors:
            depth = min(level, depth + 1)
            toc.append([depth, title, anchors[ident][0] + 1])
    if toc:
        joined.set_toc(toc)
    _save(joined, out_path)
    return {name: spot[0] + 1 for name, spot in anchors.items()}
