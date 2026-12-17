"""The Word writer: tokens in, a ``.docx`` out, through python-docx.

It reads the same token stream the HTML writer reads, so a document
renders the same structure in both. Styles come from the reference
document when it defines them and are created on demand when it does
not (a style is created, never silently replaced by another one).

What is native Word: headings, paragraphs, tables, footnotes (a real
``footnotes.xml`` part), hyperlinks and bookmarks for internal links,
Office Math for equations, images. What is approximated is stated in
``epy_export._core._mddocx.__init__``.
"""

from __future__ import annotations

import base64
import io
import json
import re
from abc import ABC, abstractmethod
from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from itertools import accumulate
from pathlib import Path
from typing import Any, cast
from urllib.parse import unquote

from docx.document import Document as DocxDocument
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK
from docx.image.exceptions import UnrecognizedImageError
from docx.image.image import Image as DocxImage
from docx.opc.constants import CONTENT_TYPE, RELATIONSHIP_TYPE
from docx.opc.packuri import PackURI
from docx.opc.part import Part
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.parser import parse_xml
from docx.oxml.xmlchemy import BaseOxmlElement, serialize_for_reading
from docx.shared import Emu, Inches, Pt, RGBColor
from docx.styles.style import _CharacterStyle, _ParagraphStyle
from docx.table import _Cell
from docx.text.paragraph import Paragraph
from docx.text.run import Run
from markdown_it.token import Token
from pygments.lexers import get_lexer_by_name
from pygments.styles import get_style_by_name
from pygments.util import ClassNotFound

from epy_export._core._mdcite._formatter import BibliographyRow
from epy_export._core._mdcite._formatter import Run as CiteRun
from epy_export._core._mddocx._omml import latex_to_omml

__all__ = ["DocxWriter", "ensure_style"]

_FILE = (
    Path(__file__).resolve().parents[2]
    / "_config"
    / "_templates"
    / "markdown_docx.epyson"
)
_PAGE_BREAK = re.compile(r'class="[^"]*page-break')
_BR = re.compile(r"^<br\s*/?>$", re.IGNORECASE)
_SIZE = re.compile(r"^(\d+(?:\.\d+)?)(px|%|cm|mm|in|pt)?$")
_BOOKMARK = re.compile(r"\W")

_PARAGRAPH_BASES = {
    "Body Text": "Normal",
    "First Paragraph": "Body Text",
    "Compact": "Body Text",
    "Block Text": "Body Text",
    "Source Code": "Normal",
    "Table Caption": "Caption",
    "Image Caption": "Caption",
    "Captioned Figure": "Normal",
    "Bibliography": "Body Text",
    "Definition Term": "Body Text",
    "Definition": "Body Text",
    "Footnote Text": "Normal",
    "Author": "Body Text",
    "Date": "Body Text",
}
_CHARACTER_STYLES = ("Verbatim Char", "Footnote Reference", "Hyperlink")


@cache
def _config() -> Mapping[str, Any]:
    data: Mapping[str, Any] = json.loads(_FILE.read_text(encoding="utf-8"))
    return data


def ensure_style(document: DocxDocument, name: str) -> str:
    """Return ``name``, creating the style when the document lacks it."""
    styles = document.styles
    if name in styles:
        return name
    if name in _CHARACTER_STYLES:
        style = cast(
            _CharacterStyle, styles.add_style(name, WD_STYLE_TYPE.CHARACTER)
        )
        if name == "Footnote Reference":
            style.font.superscript = True
        elif name == "Verbatim Char":
            style.font.name = _config()["code"]["font"]
        else:
            style.font.color.rgb = RGBColor(0x05, 0x63, 0xC1)
            style.font.underline = True
        return name
    if name == "Table":
        styles.add_style(name, WD_STYLE_TYPE.TABLE)
        return name
    style = cast(
        _ParagraphStyle, styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
    )
    base = _PARAGRAPH_BASES.get(name, "Normal")
    if base != "Normal":
        ensure_style(document, base)
    style.base_style = styles[base]
    if name == "Source Code":
        code = _config()["code"]
        style.font.name = code["font"]
        style.font.size = Pt(code["size_pt"])
        _shade(style.element.get_or_add_pPr(), code["fill"])
    return name


@dataclass
class _Format:
    bold: bool = False
    italic: bool = False
    strike: bool = False
    sub: bool = False
    sup: bool = False


class _Sink(ABC):
    """Where block content goes: the body, a table cell or a footnote."""

    @abstractmethod
    def new(self, style: str) -> Paragraph:
        """Return a fresh paragraph in ``style``."""


class _BodySink(_Sink):
    def __init__(self, document: DocxDocument) -> None:
        self.document = document

    def new(self, style: str) -> Paragraph:
        ensure_style(self.document, style)
        return self.document.add_paragraph(style=style)


class _CellSink(_Sink):
    def __init__(self, document: DocxDocument, cell: _Cell) -> None:
        self.document = document
        self.cell = cell
        self.fresh = True

    def new(self, style: str) -> Paragraph:
        ensure_style(self.document, style)
        if self.fresh:
            self.fresh = False
            paragraph = self.cell.paragraphs[0]
            paragraph.style = style
            return paragraph
        return self.cell.add_paragraph(style=style)


class _NoteSink(_Sink):
    def __init__(self, document: DocxDocument, note: BaseOxmlElement) -> None:
        self.document = document
        self.note = note

    def new(self, style: str) -> Paragraph:
        ensure_style(self.document, style)
        element = OxmlElement("w:p")
        self.note.append(element)
        paragraph = Paragraph(element, cast(Any, self.document))
        paragraph.style = style
        return paragraph


def _end(tokens: Sequence[Token], start: int) -> int:
    """Return the index of the token closing the one at ``start``."""
    depths = accumulate(token.nesting for token in tokens[start:])
    return start + next(i for i, depth in enumerate(depths) if depth == 0)


def _shade(element: Any, fill: str) -> None:
    shade = OxmlElement("w:shd")
    shade.set(qn("w:val"), "clear")
    shade.set(qn("w:color"), "auto")
    shade.set(qn("w:fill"), fill)
    element.append(shade)


def _border(parent: Any, side: str, color: str, size: int) -> None:
    edge = OxmlElement(f"w:{side}")
    edge.set(qn("w:val"), "single")
    edge.set(qn("w:sz"), str(size))
    edge.set(qn("w:space"), "0")
    edge.set(qn("w:color"), color)
    parent.append(edge)


class DocxWriter:
    """Write one token stream into one python-docx document.

    Args:
        document: The document to fill (its body is cleared by the caller).
        tokens: The token stream of the Markdown source.
        base_dir: Where relative image paths resolve.
    """

    def __init__(
        self,
        document: DocxDocument,
        tokens: Sequence[Token],
        base_dir: Path | None,
    ) -> None:
        """Index the footnotes of ``tokens`` and prepare the counters."""
        self.document = document
        self.tokens = list(tokens)
        self.base_dir = base_dir
        self.config = _config()
        self.bookmarks: set[str] = set()
        self.bookmark_ids = 0
        self.lists: list[dict[str, Any]] = []
        self.quote_depth = 0
        self.after_heading = False
        self.in_note = False
        self.notes = self._collect_notes()
        section = document.sections[0]
        width = section.page_width or Inches(8.5)
        left = section.left_margin or Inches(1)
        right = section.right_margin or Inches(1)
        self.content_width = Emu(int(width) - int(left) - int(right))

    # -- footnotes -----------------------------------------

    def _collect_notes(self) -> dict[int, list[Token]]:
        notes: dict[int, list[Token]] = {}
        index = 0
        while index < len(self.tokens):
            token = self.tokens[index]
            if token.type == "footnote_open":
                end = _end(self.tokens, index)
                notes[token.meta["id"] + 1] = self.tokens[index + 1 : end]
                index = end
            index += 1
        return notes

    def attach_footnotes(self) -> None:
        """Write the ``footnotes.xml`` part, if the document has notes."""
        if not self.notes:
            return
        namespace = (
            'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/'
            '2006/main" xmlns:m="http://schemas.openxmlformats.org/'
            'officeDocument/2006/math" xmlns:r="http://schemas.'
            'openxmlformats.org/officeDocument/2006/relationships"'
        )
        root = parse_xml(f"<w:footnotes {namespace}/>")
        seps = self.config["footnote_separators"]
        for number, kind in (
            (seps["separator"], "separator"),
            (seps["continuation"], "continuationSeparator"),
        ):
            note = OxmlElement("w:footnote")
            note.set(qn("w:type"), kind)
            note.set(qn("w:id"), str(number))
            para = OxmlElement("w:p")
            run = OxmlElement("w:r")
            run.append(OxmlElement(f"w:{kind}"))
            para.append(run)
            note.append(para)
            root.append(note)
        for number, body in self.notes.items():
            note = OxmlElement("w:footnote")
            note.set(qn("w:id"), str(number))
            root.append(note)
            sink = _NoteSink(self.document, note)
            self.in_note = True
            self._blocks(body, sink)
            self.in_note = False
            for first in note.findall(qn("w:p"))[:1]:
                mark = OxmlElement("w:r")
                props = OxmlElement("w:rPr")
                style = OxmlElement("w:rStyle")
                style.set(qn("w:val"), "FootnoteReference")
                props.append(style)
                mark.append(props)
                mark.append(OxmlElement("w:footnoteRef"))
                gap = OxmlElement("w:r")
                space = OxmlElement("w:t")
                space.set(qn("xml:space"), "preserve")
                space.text = " "
                gap.append(space)
                at = 1 if first.find(qn("w:pPr")) is not None else 0
                first.insert(at, mark)
                first.insert(at + 1, gap)
        blob = serialize_for_reading(root).encode("utf-8")
        package = self.document.part.package
        part = Part(
            PackURI("/word/footnotes.xml"),
            CONTENT_TYPE.WML_FOOTNOTES,
            blob,
            package,
        )
        self.document.part.relate_to(part, RELATIONSHIP_TYPE.FOOTNOTES)

    # -- driver -----------------------------------------

    def write(self, metadata: Mapping[str, str]) -> None:
        """Write the title block and every block of the document body.

        Args:
            metadata: Front-matter values; ``title``, ``subtitle``,
                ``author`` and ``date`` open the document.
        """
        sink = _BodySink(self.document)
        for key, style in (
            ("title", "Title"),
            ("subtitle", "Subtitle"),
            ("author", "Author"),
            ("date", "Date"),
        ):
            value = metadata.get(key)
            if value:
                sink.new(style).add_run(value)
        self._blocks(self.tokens, sink)

    def _blocks(self, tokens: Sequence[Token], sink: _Sink) -> None:
        index = 0
        while index < len(tokens):
            token = tokens[index]
            handler = getattr(self, f"_b_{token.type}", None)
            if handler is None:
                index += 1
                continue
            index = handler(tokens, index, sink)

    # -- block handlers -----------------------------------------

    def _b_heading_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        token = tokens[index]
        level = int(token.tag[1])
        paragraph = sink.new(f"Heading {level}")
        self._bookmark(paragraph, str(token.attrs.get("id", "")))
        self._inline(paragraph, tokens[index + 1].children or [])
        self.after_heading = True
        return index + 3

    def _b_paragraph_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        token = tokens[index]
        inline = tokens[index + 1]
        if self.in_note:
            style = "Footnote Text"
        elif self.quote_depth:
            style = "Block Text"
        elif self.lists or token.hidden:
            style = "Compact"
        elif self.after_heading:
            style = "First Paragraph"
        else:
            style = "Body Text"
        self.after_heading = False
        paragraph = sink.new(style)
        self._list_marker(paragraph)
        self._inline(paragraph, inline.children or [])
        return index + 3

    def _b_figure(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        token = tokens[index]
        image = (token.children or [])[0]
        paragraph = sink.new("Captioned Figure")
        paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
        self._bookmark(paragraph, str(token.attrs.get("id", "")))
        self._picture(paragraph, image)
        caption = sink.new("Image Caption")
        self._inline(caption, image.children or [])
        self.after_heading = False
        return index + 1

    def _b_fence(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        token = tokens[index]
        info = token.info.strip()
        if info.startswith("{="):
            return index + 1
        language = ""
        if info.startswith("{"):
            found = re.search(r"\.([\w+#-]+)", info)
            language = found.group(1) if found else ""
        else:
            language = info.split()[0] if info else ""
        paragraph = sink.new("Source Code")
        text = token.content.removesuffix("\n")
        for color, value in self._code_tokens(text, language):
            for number, piece in enumerate(value.split("\n")):
                if number:
                    paragraph.add_run().add_break()
                if not piece:
                    continue
                run = paragraph.add_run(piece)
                run.style = ensure_style(self.document, "Verbatim Char")
                if color:
                    run.font.color.rgb = RGBColor.from_string(color.upper())
        self.after_heading = False
        return index + 1

    def _code_tokens(
        self, text: str, language: str
    ) -> list[tuple[str, str]]:
        """Split code into ``(hex colour or "", text)`` pieces."""
        if not language:
            return [("", text)]
        try:
            lexer = get_lexer_by_name(language, stripnl=False, ensurenl=False)
        except ClassNotFound:
            return [("", text)]
        style = get_style_by_name(self.config["code"]["pygments_style"])
        return [
            (style.style_for_token(kind)["color"] or "", value)
            for kind, value in lexer.get_tokens(text)
        ]

    def _b_hr(self, tokens: Sequence[Token], index: int, sink: _Sink) -> int:
        paragraph = sink.new("Body Text")
        borders = OxmlElement("w:pBdr")
        _border(borders, "bottom", "808080", 6)
        paragraph._p.get_or_add_pPr().append(borders)
        return index + 1

    def _b_html_block(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        if _PAGE_BREAK.search(tokens[index].content):
            sink.new("Body Text").add_run().add_break(WD_BREAK.PAGE)
        return index + 1

    def _b_blockquote_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        end = _end(tokens, index)
        self.quote_depth += 1
        self._blocks(tokens[index + 1 : end], sink)
        self.quote_depth -= 1
        return end + 1

    def _list(
        self, tokens: Sequence[Token], index: int, sink: _Sink,
        ordered: bool,
    ) -> int:
        end = _end(tokens, index)
        start = int(tokens[index].attrs.get("start", 1))
        context: dict[str, Any] = {"ordered": ordered, "n": start - 1,
                                   "marker": None}
        self.lists.append(context)
        position = index + 1
        while position < end:
            item_end = _end(tokens, position)
            item = tokens[position]
            context["n"] += 1
            context["marker"] = self._marker(context, item)
            self._blocks(tokens[position + 1 : item_end], sink)
            context["marker"] = None
            position = item_end + 1
        self.lists.pop()
        return end + 1

    def _marker(self, context: Mapping[str, Any], item: Token) -> str:
        look = self.config["list"]
        if item.meta and "task" in item.meta:
            return str(look["task_done" if item.meta["task"] else "task_open"])
        if context["ordered"]:
            return f"{context['n']}."
        return str(look["bullet"])

    def _b_bullet_list_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        return self._list(tokens, index, sink, ordered=False)

    def _b_ordered_list_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        return self._list(tokens, index, sink, ordered=True)

    def _list_marker(self, paragraph: Paragraph) -> None:
        """Indent a list paragraph and give the first one its marker."""
        if not self.lists:
            return
        look = self.config["list"]
        depth = len(self.lists)
        paragraph.paragraph_format.left_indent = Inches(
            look["indent_in"] * depth
        )
        paragraph.paragraph_format.first_line_indent = -Inches(
            look["hanging_in"]
        )
        context = self.lists[-1]
        if context["marker"] is not None:
            paragraph.add_run(f"{context['marker']}\t")
            context["marker"] = None

    def _b_dl_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        end = _end(tokens, index)
        position = index + 1
        while position < end:
            token = tokens[position]
            if token.type == "dt_open":
                paragraph = sink.new("Definition Term")
                self._inline(
                    paragraph, tokens[position + 1].children or [],
                    _Format(bold=True),
                )
                position += 3
            else:
                close = _end(tokens, position)
                before = len(self.lists)
                self.lists.append({"ordered": False, "n": 0, "marker": None})
                self._blocks(tokens[position + 1 : close], sink)
                del self.lists[before:]
                position = close + 1
        return end + 1

    def _b_div_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        end = _end(tokens, index)
        classes = str(tokens[index].attrs.get("class", "")).split()
        kind = next(
            (c.removeprefix("callout-") for c in classes
             if c.startswith("callout-") and c != "callout-title"
             and c != "callout-titled"),
            "",
        )
        body = tokens[index + 1 : end]
        if kind in self.config["callouts"]:
            self._callout(kind, body)
        elif "callout-title" in classes:
            paragraph = sink.new("Body Text")
            for inner in body:
                if inner.type == "inline":
                    self._inline(paragraph, inner.children or [],
                                 _Format(bold=True))
        else:
            self._blocks(body, sink)
        return end + 1

    def _callout(self, kind: str, body: Sequence[Token]) -> None:
        look = self.config["callouts"][kind]
        table = self.document.add_table(rows=1, cols=1)
        cell = table.cell(0, 0)
        props = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        _border(borders, "left", look["border"],
                self.config["callout_border_eighths_pt"])
        props.append(borders)
        _shade(props, look["fill"])
        self._blocks(body, _CellSink(self.document, cell))
        self.document.add_paragraph(style=ensure_style(
            self.document, "Body Text"))

    # -- tables -----------------------------------------

    def _b_table_open(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        end = _end(tokens, index)
        body = tokens[index + 1 : end]
        caption = [
            t for k, t in enumerate(body)
            if k > 0 and body[k - 1].type == "caption_open"
        ]
        rows: list[list[tuple[Token, bool, str]]] = []
        position = 0
        in_head = False
        while position < len(body):
            token = body[position]
            if token.type == "thead_open":
                in_head = True
            elif token.type == "thead_close":
                in_head = False
            elif token.type == "tr_open":
                row: list[tuple[Token, bool, str]] = []
                close = _end(body, position)
                cell = position + 1
                while cell < close:
                    cell_end = _end(body, cell)
                    align = str(body[cell].attrs.get("style", ""))
                    row.append((body[cell + 1], in_head, align))
                    cell = cell_end + 1
                rows.append(row)
                position = close
            position += 1
        if caption:
            holder = sink.new("Table Caption")
            self._inline(holder, caption[0].children or [])
        table = self.document.add_table(rows=len(rows), cols=len(rows[0]))
        table.style = ensure_style(self.document, "Table")
        self._table_look(table)
        for r, row in enumerate(rows):
            for c, (inline, header, align) in enumerate(row):
                cell = table.cell(r, c)
                paragraph = _CellSink(self.document, cell).new("Compact")
                if "right" in align:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.RIGHT
                elif "center" in align:
                    paragraph.alignment = WD_ALIGN_PARAGRAPH.CENTER
                self._inline(
                    paragraph, inline.children or [], _Format(bold=header)
                )
                if header:
                    self._header_border(cell)
        if any(h for _, h, _ in rows[0]):
            row_props = table.rows[0]._tr.get_or_add_trPr()
            row_props.append(OxmlElement("w:tblHeader"))
        self.document.add_paragraph(
            style=ensure_style(self.document, "Compact"))
        self.after_heading = False
        return end + 1

    def _table_look(self, table: Any) -> None:
        look = self.config["table"]
        props = table._tbl.tblPr
        borders = OxmlElement("w:tblBorders")
        for side in ("top", "bottom", "insideH"):
            _border(borders, side, look["border_color"],
                    look["border_eighths_pt"])
        props.insert_element_before(
            borders, "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
            "w:tblCaption", "w:tblDescription",
        )
        for old in props.findall(qn("w:tblW")):
            props.remove(old)
        width = OxmlElement("w:tblW")
        props.insert_element_before(
            width, "w:jc", "w:tblCellSpacing", "w:tblInd", "w:tblBorders",
            "w:shd", "w:tblLayout", "w:tblCellMar", "w:tblLook",
            "w:tblCaption", "w:tblDescription",
        )
        width.set(qn("w:type"), "pct")
        width.set(qn("w:w"), "5000")

    def _header_border(self, cell: _Cell) -> None:
        look = self.config["table"]
        props = cell._tc.get_or_add_tcPr()
        borders = OxmlElement("w:tcBorders")
        _border(borders, "bottom", "000000", look["header_border_eighths_pt"])
        props.append(borders)

    # -- bibliography -----------------------------------------

    def _b_bibliography(
        self, tokens: Sequence[Token], index: int, sink: _Sink
    ) -> int:
        rows: Sequence[BibliographyRow] = tokens[index].meta["rows"]
        for row in rows:
            paragraph = sink.new("Bibliography")
            if row.label:
                paragraph.add_run(f"{row.label} ")
            for piece in row.runs:
                self._cite_run(paragraph, piece)
        return index + 1

    def _cite_run(self, paragraph: Paragraph, piece: CiteRun) -> None:
        run = paragraph.add_run(piece.text)
        run.italic = piece.italic or None
        run.bold = piece.bold or None
        run.font.superscript = piece.sup or None

    # -- inline -----------------------------------------

    def _bookmark(self, paragraph: Paragraph, name: str) -> None:
        clean = _BOOKMARK.sub("_", name)[:40]
        if not clean or clean in self.bookmarks:
            return
        if not (clean[0].isalpha() or clean[0] == "_"):
            clean = f"_{clean}"[:40]
        self.bookmarks.add(clean)
        self.bookmark_ids += 1
        start = OxmlElement("w:bookmarkStart")
        start.set(qn("w:id"), str(self.bookmark_ids))
        start.set(qn("w:name"), clean)
        end = OxmlElement("w:bookmarkEnd")
        end.set(qn("w:id"), str(self.bookmark_ids))
        paragraph._p.append(start)
        paragraph._p.append(end)

    def _run(
        self, paragraph: Paragraph, container: Any, text: str,
        fmt: _Format, style: str | None = None,
    ) -> Run:
        element = OxmlElement("w:r")
        container.append(element)
        run = Run(element, paragraph)
        run.text = text
        if fmt.bold:
            run.bold = True
        if fmt.italic:
            run.italic = True
        if fmt.strike:
            run.font.strike = True
        if fmt.sub:
            run.font.subscript = True
        if fmt.sup:
            run.font.superscript = True
        if style is not None:
            run.style = ensure_style(self.document, style)
        return run

    def _inline(
        self,
        paragraph: Paragraph,
        children: Sequence[Token],
        base: _Format | None = None,
    ) -> None:
        fmt = _Format(**vars(base)) if base else _Format()
        stack: list[_Format] = []
        container: Any = paragraph._p
        containers: list[Any] = []
        for child in children:
            kind = child.type
            if kind == "text":
                self._run(paragraph, container, child.content, fmt)
            elif kind == "softbreak":
                self._run(paragraph, container, " ", fmt)
            elif kind == "hardbreak":
                self._run(paragraph, container, "", fmt).add_break()
            elif kind in {"em_open", "strong_open", "s_open",
                          "script_sub_open", "script_sup_open"}:
                stack.append(_Format(**vars(fmt)))
                if kind == "em_open":
                    fmt.italic = True
                elif kind == "strong_open":
                    fmt.bold = True
                elif kind == "s_open":
                    fmt.strike = True
                elif kind == "script_sub_open":
                    fmt.sub = True
                else:
                    fmt.sup = True
            elif kind in {"em_close", "strong_close", "s_close",
                          "script_sub_close", "script_sup_close"}:
                fmt = stack.pop()
            elif kind == "code_inline":
                if not (child.meta and "raw" in child.meta):
                    self._run(paragraph, container, child.content, fmt,
                              "Verbatim Char")
            elif kind == "link_open":
                containers.append(container)
                container = self._hyperlink(paragraph, child)
            elif kind == "link_close":
                container = containers.pop()
            elif kind == "image":
                self._picture(paragraph, child, container)
            elif kind in {"math_inline", "math_display"}:
                math = latex_to_omml(
                    child.content, display=kind == "math_display"
                )
                container.append(math)
            elif kind == "footnote_ref":
                self._note_reference(paragraph, container, child)
            elif kind == "cite":
                self._citation(paragraph, container, child, fmt)
            elif kind == "span_open":
                self._bookmark(paragraph, str(child.attrs.get("id", "")))
            elif kind == "html_inline" and _BR.match(child.content.strip()):
                self._run(paragraph, container, "", fmt).add_break()

    def _hyperlink(self, paragraph: Paragraph, token: Token) -> Any:
        href = str(token.attrs.get("href", ""))
        element = OxmlElement("w:hyperlink")
        if href.startswith("#"):
            element.set(qn("w:anchor"), _BOOKMARK.sub("_", href[1:])[:40])
        else:
            relation = paragraph.part.relate_to(
                href, RELATIONSHIP_TYPE.HYPERLINK, is_external=True
            )
            element.set(qn("r:id"), relation)
        paragraph._p.append(element)
        return element

    def _note_reference(
        self, paragraph: Paragraph, container: Any, token: Token
    ) -> None:
        number = token.meta["id"] + 1
        style = ensure_style(self.document, "Footnote Reference")
        run = OxmlElement("w:r")
        props = OxmlElement("w:rPr")
        marker = OxmlElement("w:rStyle")
        marker.set(qn("w:val"), self.document.styles[style].style_id)
        props.append(marker)
        run.append(props)
        reference = OxmlElement("w:footnoteReference")
        reference.set(qn("w:id"), str(number))
        run.append(reference)
        container.append(run)

    def _citation(
        self, paragraph: Paragraph, container: Any, token: Token,
        fmt: _Format,
    ) -> None:
        runs: Sequence[CiteRun] | None = token.meta.get("runs")
        if runs is None:
            self._run(paragraph, container, token.content, fmt)
            return
        for piece in runs:
            style = _Format(**vars(fmt))
            style.italic = style.italic or piece.italic
            style.bold = style.bold or piece.bold
            style.sup = style.sup or piece.sup
            self._run(paragraph, container, piece.text, style)

    def _picture(
        self, paragraph: Paragraph, token: Token, container: Any = None,
    ) -> None:
        src = unquote(str(token.attrs.get("src", "")))
        alt = "".join(c.content for c in token.children or [])
        source: Any = None
        if src.startswith("data:") and ";base64," in src:
            source = io.BytesIO(base64.b64decode(src.split(",", 1)[1]))
        elif src and not re.match(r"^[a-z][a-z0-9+.-]*://", src):
            path = Path(src)
            if not path.is_absolute() and self.base_dir is not None:
                path = self.base_dir / path
            if path.is_file():
                source = str(path)
        target = container if container is not None else paragraph._p
        if source is None:
            self._run(paragraph, target, f"[{alt}]" if alt else "",
                      _Format(italic=True))
            return
        run = Run(OxmlElement("w:r"), paragraph)
        target.append(run._r)
        try:
            width = self._width(token) or self._native_width(source)
            run.add_picture(source, width=width)
        except UnrecognizedImageError as error:
            raise ValueError(
                f"image {src!r} is not a format Word embeds: {error}"
            ) from error

    def _native_width(self, source: Any) -> Emu | None:
        """The image's own width when it is wider than the page text."""
        if isinstance(source, io.BytesIO):
            source.seek(0)
        image = DocxImage.from_file(source)
        if isinstance(source, io.BytesIO):
            source.seek(0)
        if int(image.width) > int(self.content_width):
            return self.content_width
        return None

    def _width(self, token: Token) -> Emu | None:
        value = token.attrs.get("width")
        if value is None:
            return None
        found = _SIZE.match(str(value))
        if found is None:
            return None
        number = float(found.group(1))
        unit = found.group(2) or "px"
        if unit == "%":
            return Emu(int(int(self.content_width) * number / 100))
        factors = {"px": int(self.config["image"]["pixel_to_emu"]),
                   "cm": 360000, "mm": 36000, "in": 914400, "pt": 12700}
        return Emu(int(number * factors[unit]))
