"""Text of a slide: Markdown blocks and inlines as DrawingML paragraphs.

A :class:`Pen` writes the ``<a:p>`` elements of one text body. Pictures and
tables found among the blocks are not text: the pen hands them back for the
slide writer to place as shapes.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from copy import deepcopy
from dataclasses import dataclass
from itertools import accumulate
from typing import Any

from markdown_it.token import Token
from pptx.opc.constants import RELATIONSHIP_TYPE
from pptx.opc.package import XmlPart
from pptx.oxml import parse_xml
from pptx.oxml.ns import qn
from pptx.oxml.xmlchemy import BaseOxmlElement, OxmlElement

from epy_export._core._markdown_writers._docx_omml import latex_to_omml
from epy_export._core._markdown_writers._media_table import (
    TableData,
    read_table,
)

__all__ = ["Format", "Pen", "plain_text"]

_A14 = "http://schemas.microsoft.com/office/drawing/2010/main"
_BASELINE = {"sub": "-25000", "sup": "30000"}


def _end(tokens: Sequence[Token], start: int) -> int:
    depths = accumulate(token.nesting for token in tokens[start:])
    return start + next(i for i, depth in enumerate(depths) if depth == 0)


def plain_text(children: Sequence[Token]) -> str:
    """Return the text of inline tokens with no formatting."""
    out: list[str] = []
    for child in children:
        if child.type in {"text", "code_inline", "math_inline"}:
            out.append(child.content)
        elif child.type == "cite":
            out.append(str(child.meta.get("text", child.content)))
        elif child.type in {"softbreak", "hardbreak"}:
            out.append(" ")
    return "".join(out)


@dataclass
class Format:
    bold: bool = False
    italic: bool = False
    strike: bool = False
    script: str = ""
    code: bool = False
    size: int = 0


@dataclass
class Placed:
    """What the pen found that is a shape, not text.

    Attributes:
        pictures: The image tokens, in document order.
        tables: The tables, in document order.
    """

    pictures: list[Token]
    tables: list[TableData]


class Pen:
    """Write blocks into the paragraphs of one ``<a:txBody>``.

    Args:
        part: The slide part (hyperlinks are related to it).
        config: The writer's declared look (``markdown_pptx.epyson``).
        language: The ``lang`` tag of the runs (``en-US``).
    """

    def __init__(
        self, part: XmlPart, config: Mapping[str, Any], language: str
    ) -> None:
        """Hold the part the links belong to and the declared look."""
        self.part = part
        self.config = config
        self.language = language
        self.placed = Placed([], [])
        self.body: BaseOxmlElement = OxmlElement("p:txBody")
        self.lists: list[dict[str, Any]] = []
        self.quote_depth = 0
        self.lead = ""

    # -- paragraphs -----------------------------------------

    def use(self, body: BaseOxmlElement) -> None:
        """Make ``body`` (a ``<a:txBody>`` or ``<p:txBody>``) the target."""
        for old in body.findall(qn("a:p")):
            body.remove(old)
        self.body = body

    def _paragraph(
        self,
        *,
        indent: int = 0,
        level: int | None = None,
        marker: str = "none",
        start: int = 1,
    ) -> BaseOxmlElement:
        """Append an ``<a:p>``; ``marker`` is none, bullet or number."""
        para = OxmlElement("a:p")
        props = OxmlElement("a:pPr")
        if marker == "bullet":
            props.set("lvl", str(level or 0))
        elif marker == "number":
            step = int(self.config["list"]["marker_indent_emu"])
            props.set("lvl", str(level or 0))
            props.set("marL", str(indent + step))
            props.set("indent", str(-step))
            font = OxmlElement("a:buFont")
            font.set("typeface", "+mj-lt")
            props.append(font)
            number = OxmlElement("a:buAutoNum")
            number.set("type", "arabicPeriod")
            if start != 1:
                number.set("startAt", str(start))
            props.append(number)
        else:
            props.set("marL", str(indent))
            props.set("indent", "0")
            props.append(OxmlElement("a:buNone"))
        para.append(props)
        self.body.append(para)
        return para

    def _plain(self, align: str) -> BaseOxmlElement:
        """Append a paragraph with no bullet rule of its own."""
        para = OxmlElement("a:p")
        if align:
            props = OxmlElement("a:pPr")
            props.set("algn", align)
            para.append(props)
        self.body.append(para)
        return para

    def line(
        self,
        children: Sequence[Token],
        base: Format | None = None,
        align: str = "",
    ) -> None:
        """Write inline tokens as one plain paragraph (a title line)."""
        self.inline(self._plain(align), children, base)

    def text(
        self, value: str, *, align: str = "", fmt: Format | None = None
    ) -> None:
        """Write ``value`` as one plain paragraph."""
        self._run(self._plain(align), value, fmt or Format())

    def numbered(self, number: int, tokens: Sequence[Token]) -> None:
        """Write ``tokens`` with ``number.`` ahead of the first text."""
        self.lead = f"{number}. "
        self.blocks(tokens)
        self.lead = ""

    # -- blocks -----------------------------------------

    def blocks(self, tokens: Sequence[Token]) -> None:
        """Write ``tokens`` (block tokens) as paragraphs."""
        index = 0
        while index < len(tokens):
            handler = getattr(self, f"_b_{tokens[index].type}", None)
            index = index + 1 if handler is None else handler(tokens, index)

    def _b_heading_open(self, tokens: Sequence[Token], index: int) -> int:
        para = self._paragraph()
        self.inline(para, tokens[index + 1].children or [], Format(bold=True))
        return index + 3

    def _b_paragraph_open(self, tokens: Sequence[Token], index: int) -> int:
        children = tokens[index + 1].children or []
        if self.lists:
            para = self._item_paragraph()
        elif self.quote_depth:
            para = self._paragraph(
                indent=self.quote_depth * int(self.config["quote_indent_emu"])
            )
        else:
            para = self._paragraph()
        if self.lead:
            self._run(para, self.lead, Format())
            self.lead = ""
        self.inline(para, children)
        return index + 3

    def _b_figure(self, tokens: Sequence[Token], index: int) -> int:
        self.placed.pictures.append((tokens[index].children or [])[0])
        return index + 1

    def _b_fence(self, tokens: Sequence[Token], index: int) -> int:
        token = tokens[index]
        if token.info.strip().startswith("{="):
            return index + 1
        size = round(float(self.config["code"]["size_pt"]) * 100)
        for line in token.content.removesuffix("\n").split("\n"):
            para = self._paragraph()
            if line:
                self._run(para, line, Format(code=True, size=size))
        return index + 1

    def _b_blockquote_open(self, tokens: Sequence[Token], index: int) -> int:
        end = _end(tokens, index)
        self.quote_depth += 1
        self.blocks(tokens[index + 1 : end])
        self.quote_depth -= 1
        return end + 1

    def _b_div_open(self, tokens: Sequence[Token], index: int) -> int:
        end = _end(tokens, index)
        self.blocks(tokens[index + 1 : end])
        return end + 1

    def _b_table_open(self, tokens: Sequence[Token], index: int) -> int:
        end = _end(tokens, index)
        self.placed.tables.append(read_table(tokens[index + 1 : end]))
        return end + 1

    def _b_dl_open(self, tokens: Sequence[Token], index: int) -> int:
        end = _end(tokens, index)
        position = index + 1
        step = int(self.config["definition_indent_emu"])
        while position < end:
            token = tokens[position]
            if token.type == "dt_open":
                para = self._paragraph()
                self.inline(
                    para,
                    tokens[position + 1].children or [],
                    Format(bold=True),
                )
                position += 3
            else:
                close = _end(tokens, position)
                for inner in range(position + 1, close):
                    if tokens[inner].type == "inline":
                        para = self._paragraph(indent=step)
                        self.inline(para, tokens[inner].children or [])
                position = close + 1
        return end + 1

    def _b_bibliography(self, tokens: Sequence[Token], index: int) -> int:
        for row in tokens[index].meta["rows"]:
            para = self._paragraph()
            if row.label:
                self._run(para, f"{row.label} ", Format())
            for piece in row.runs:
                self._run(
                    para,
                    piece.text,
                    Format(
                        bold=piece.bold,
                        italic=piece.italic,
                        script="sup" if piece.sup else "",
                    ),
                )
        return index + 1

    # -- lists -----------------------------------------

    def _list(
        self, tokens: Sequence[Token], index: int, *, ordered: bool
    ) -> int:
        end = _end(tokens, index)
        context: dict[str, Any] = {
            "ordered": ordered,
            "start": int(tokens[index].attrs.get("start", 1)),
            "fresh": False,
            "task": None,
        }
        self.lists.append(context)
        position = index + 1
        while position < end:
            item_end = _end(tokens, position)
            item = tokens[position]
            context["fresh"] = True
            context["task"] = (
                item.meta["task"]
                if item.meta and "task" in item.meta
                else None
            )
            self.blocks(tokens[position + 1 : item_end])
            position = item_end + 1
            context["start"] = context["start"] + 1
        self.lists.pop()
        return end + 1

    def _b_bullet_list_open(self, tokens: Sequence[Token], index: int) -> int:
        return self._list(tokens, index, ordered=False)

    def _b_ordered_list_open(self, tokens: Sequence[Token], index: int) -> int:
        return self._list(tokens, index, ordered=True)

    def _item_paragraph(self) -> BaseOxmlElement:
        """Return the paragraph of the next list text: marked or continued."""
        context = self.lists[-1]
        depth = len(self.lists) - 1
        step = int(self.config["list"]["level_step_emu"])
        if not context["fresh"]:
            return self._paragraph(
                indent=int(self.config["list"]["marker_indent_emu"])
                + depth * step
            )
        context["fresh"] = False
        para = self._paragraph(
            indent=depth * step,
            level=depth,
            marker="number" if context["ordered"] else "bullet",
            start=context["start"],
        )
        task = context["task"]
        if task is not None:
            look = self.config["list"]
            mark = look["task_done" if task else "task_open"]
            self._run(para, f"{mark} ", Format())
        return para

    # -- inline -----------------------------------------

    def _run(
        self,
        para: BaseOxmlElement,
        text: str,
        fmt: Format,
        href: str = "",
    ) -> None:
        run = OxmlElement("a:r")
        props = OxmlElement("a:rPr")
        props.set("lang", self.language)
        if fmt.bold:
            props.set("b", "1")
        if fmt.italic:
            props.set("i", "1")
        if fmt.size:
            props.set("sz", str(fmt.size))
        if fmt.strike:
            props.set("strike", "sngStrike")
        if fmt.script:
            props.set("baseline", _BASELINE[fmt.script])
        if fmt.code:
            face = OxmlElement("a:latin")
            face.set("typeface", str(self.config["code"]["font"]))
            props.append(face)
        if href:
            link = OxmlElement("a:hlinkClick")
            link.set(
                qn("r:id"),
                self.part.relate_to(
                    href, RELATIONSHIP_TYPE.HYPERLINK, is_external=True
                ),
            )
            props.append(link)
        run.append(props)
        body = OxmlElement("a:t")
        body.text = text
        run.append(body)
        para.append(run)

    def _break(self, para: BaseOxmlElement) -> None:
        para.append(OxmlElement("a:br"))

    def _math(self, para: BaseOxmlElement, token: Token) -> None:
        omml = latex_to_omml(
            token.content, display=token.type == "math_display"
        )
        wrapper = parse_xml(f'<a14:m xmlns:a14="{_A14}"/>')
        wrapper.append(deepcopy(omml))
        para.append(wrapper)

    def inline(
        self,
        para: BaseOxmlElement,
        children: Sequence[Token],
        base: Format | None = None,
    ) -> None:
        """Write inline tokens as runs of ``para``."""
        fmt = Format(**vars(base)) if base else Format()
        stack: list[Format] = []
        href = ""
        for child in children:
            kind = child.type
            if kind == "text":
                if child.content:
                    self._run(para, child.content, fmt, href)
            elif kind == "softbreak":
                self._run(para, " ", fmt, href)
            elif kind == "hardbreak":
                self._break(para)
            elif kind in {
                "em_open",
                "strong_open",
                "s_open",
                "script_sub_open",
                "script_sup_open",
            }:
                stack.append(Format(**vars(fmt)))
                if kind == "em_open":
                    fmt.italic = True
                elif kind == "strong_open":
                    fmt.bold = True
                elif kind == "s_open":
                    fmt.strike = True
                else:
                    fmt.script = "sub" if kind == "script_sub_open" else "sup"
            elif kind in {
                "em_close",
                "strong_close",
                "s_close",
                "script_sub_close",
                "script_sup_close",
            }:
                fmt = stack.pop()
            elif kind == "code_inline":
                if not (child.meta and "raw" in child.meta):
                    code = Format(**vars(fmt))
                    code.code = True
                    self._run(para, child.content, code, href)
            elif kind == "link_open":
                target = str(child.attrs.get("href", ""))
                href = "" if target.startswith("#") else target
            elif kind == "link_close":
                href = ""
            elif kind == "image":
                self.placed.pictures.append(child)
            elif kind in {"math_inline", "math_display"}:
                self._math(para, child)
            elif kind == "footnote_ref":
                mark = Format(**vars(fmt))
                mark.script = "sup"
                self._run(para, str(child.meta["id"] + 1), mark, href)
            elif kind == "cite":
                self._cite(para, child, fmt, href)
            elif kind == "html_inline" and child.content.strip().lower() in {
                "<br>",
                "<br/>",
                "<br />",
            }:
                self._break(para)

    def _cite(
        self, para: BaseOxmlElement, token: Token, fmt: Format, href: str
    ) -> None:
        runs = token.meta.get("runs")
        if runs is None:
            self._run(para, token.content, fmt, href)
            return
        for piece in runs:
            style = Format(**vars(fmt))
            style.italic = style.italic or piece.italic
            style.bold = style.bold or piece.bold
            if piece.sup:
                style.script = "sup"
            self._run(para, piece.text, style, href)

    def cell(self, inline: Token, *, header: bool, align: str) -> None:
        """Write one table cell's text as a paragraph."""
        para = OxmlElement("a:p")
        mark = {"right": "r", "center": "ctr"}
        sides = [v for k, v in mark.items() if k in align]
        if sides:
            props = OxmlElement("a:pPr")
            props.set("algn", sides[0])
            para.append(props)
        self.body.append(para)
        self.inline(para, inline.children or [], Format(bold=header))
