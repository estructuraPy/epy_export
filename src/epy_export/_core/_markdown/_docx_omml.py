r"""LaTeX math to Office Math (OMML) for the Word writer.

Word does not read LaTeX; it reads OMML. This module parses the subset
of LaTeX that engineering documents use (fractions, roots, scripts,
big operators with limits, ``\left``/``\right`` delimiters, accents,
styled text, matrices and aligned environments) and builds the
matching ``<m:oMath>`` element. A command it does not know is written
as the literal text of the command, which is what Pandoc does, so one
unusual symbol never stops an export.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any

from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.oxml.xmlchemy import BaseOxmlElement

__all__ = ["latex_to_omml"]

_FILE = (
    Path(__file__).resolve().parents[2]
    / "_config"
    / "_mappings"
    / "markdown_latex_symbols.epyson"
)
_TOKEN = re.compile(r"\\(?:[A-Za-z]+|.)|[{}^_&']|\s+|[^\\{}^_&'\s]")


@cache
def _data() -> Mapping[str, Any]:
    data: Mapping[str, Any] = json.loads(_FILE.read_text(encoding="utf-8"))
    return data


def _m(tag: str, **attrs: str) -> BaseOxmlElement:
    element = OxmlElement(f"m:{tag}")
    for key, value in attrs.items():
        element.set(qn(f"m:{key}"), value)
    return element


def _sub(parent: BaseOxmlElement, tag: str, **attrs: str) -> BaseOxmlElement:
    element = _m(tag, **attrs)
    parent.append(element)
    return element


def _run(text: str, style: str = "") -> BaseOxmlElement:
    """Build ``<m:r>`` holding ``text``; ``style`` is an OMML ``sty``."""
    run = _m("r")
    if style:
        props = _sub(run, "rPr")
        _sub(props, "sty", val=style)
    holder = _sub(run, "t")
    holder.text = text
    if text != text.strip():
        holder.set(qn("xml:space"), "preserve")
    return run


class _Atom:
    """What one token or group reads as: elements, or a big operator."""

    def __init__(
        self, elements: list[BaseOxmlElement], nary: str = ""
    ) -> None:
        self.elements = elements
        self.nary = nary


def _restyle(elements: list[BaseOxmlElement], style: str) -> None:
    """Give every run in ``elements`` the OMML style ``style``."""
    for run in elements:
        for text in run.iter(qn("m:r")):
            props = text.find(qn("m:rPr"))
            if props is None:
                props = _m("rPr")
                text.insert(0, props)
            for old in props.findall(qn("m:sty")):
                props.remove(old)
            _sub(props, "sty", val=style)


class _Parser:
    """A recursive-descent reader over the tokens of one formula."""

    def __init__(self, text: str) -> None:
        self.tokens = [t for t in _TOKEN.findall(text) if not t.isspace()]
        self.pos = 0
        self.data = _data()

    # -- token helpers ---------------------------------------------------

    def _peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _next(self) -> str | None:
        token = self._peek()
        if token is not None:
            self.pos += 1
        return token

    def _group(self) -> list[BaseOxmlElement]:
        """Read one ``{...}`` group or a single atom, as elements."""
        if self._peek() == "{":
            self._next()
            elements = self._sequence(stop={"}"})
            if self._peek() == "}":
                self._next()
            return elements
        return self._atom().elements

    def _raw_group(self) -> str:
        r"""Read ``{text}`` as raw characters (for ``\text``)."""
        if self._peek() != "{":
            return self._next() or ""
        self._next()
        depth = 1
        pieces: list[str] = []
        while (token := self._next()) is not None:
            if token == "{":
                depth += 1
            elif token == "}":
                depth -= 1
                if depth == 0:
                    break
            pieces.append(token)
        return "".join(pieces)

    # -- grammar ---------------------------------------------------------

    def parse(self) -> list[BaseOxmlElement]:
        """Parse the whole formula."""
        return self._sequence(stop=set())

    def _sequence(self, stop: set[str]) -> list[BaseOxmlElement]:
        out: list[BaseOxmlElement] = []
        while (token := self._peek()) is not None and token not in stop:
            if token == "\\right":
                break
            if token in {"&", "\\\\"}:
                self._next()
                continue
            out.extend(self._term())
        return out

    def _term(self) -> list[BaseOxmlElement]:
        """Read an atom with its sub- and superscripts."""
        atom = self._atom()
        sub: list[BaseOxmlElement] | None = None
        sup: list[BaseOxmlElement] | None = None
        while self._peek() in {"^", "_", "'"}:
            mark = self._next()
            if mark == "'":
                sup = (sup or []) + [_run("\u2032")]
            elif mark == "^":
                sup = (sup or []) + self._group()
            else:
                sub = (sub or []) + self._group()
        if atom.nary:
            return [self._nary(atom.nary, sub, sup)]
        if sub is None and sup is None:
            return atom.elements
        return [self._scripts(atom.elements, sub, sup)]

    @staticmethod
    def _scripts(
        base: list[BaseOxmlElement],
        sub: list[BaseOxmlElement] | None,
        sup: list[BaseOxmlElement] | None,
    ) -> BaseOxmlElement:
        tag = "sSubSup" if sub and sup else "sSup" if sup else "sSub"
        node = _m(tag)
        _sub(node, f"{tag}Pr")
        body = _sub(node, "e")
        for child in base:
            body.append(child)
        if sub is not None:
            holder = _sub(node, "sub")
            for child in sub:
                holder.append(child)
        if sup is not None:
            holder = _sub(node, "sup")
            for child in sup:
                holder.append(child)
        return node

    def _nary(
        self,
        mark: str,
        sub: list[BaseOxmlElement] | None,
        sup: list[BaseOxmlElement] | None,
    ) -> BaseOxmlElement:
        node = _m("nary")
        props = _sub(node, "naryPr")
        _sub(props, "chr", val=mark)
        if sub is None:
            _sub(props, "subHide", val="1")
        if sup is None:
            _sub(props, "supHide", val="1")
        lower = _sub(node, "sub")
        for child in sub or []:
            lower.append(child)
        upper = _sub(node, "sup")
        for child in sup or []:
            upper.append(child)
        operand = _sub(node, "e")
        for child in self._term():
            operand.append(child)
        return node

    def _atom(self) -> _Atom:
        token = self._next()
        if token is None or token == "}":
            return _Atom([])
        if token == "{":
            inner = self._sequence(stop={"}"})
            if self._peek() == "}":
                self._next()
            return _Atom(inner)
        if token.startswith("\\"):
            return self._command(token[1:])
        return _Atom([_run(token)])

    def _command(self, name: str) -> _Atom:
        data = self.data
        if name in data["spaces"]:
            return _Atom([_run(data["spaces"][name])])
        if name in data["symbols"]:
            return _Atom([_run(data["symbols"][name], "p")])
        if name in data["nary"]:
            return _Atom([], nary=data["nary"][name])
        if name in data["functions"]:
            return _Atom([_run(name, "p")])
        if name in data["accents"]:
            return _Atom([self._accent(data["accents"][name])])
        if name in {"frac", "dfrac", "tfrac"}:
            return _Atom([self._fraction()])
        if name == "sqrt":
            return _Atom([self._root()])
        if name == "left":
            return _Atom([self._delimited()])
        if name == "begin":
            return _Atom([self._environment()])
        if name in data["styles"]:
            return _Atom(self._styled(name))
        if name == "tag":
            self._raw_group()
            return _Atom([])
        if name in {"limits", "nolimits", "displaystyle", "textstyle"}:
            return _Atom([])
        return _Atom([_run("\\" + name)])

    def _styled(self, name: str) -> list[BaseOxmlElement]:
        style = self.data["styles"][name]
        if name == "mathbb":
            table = self.data["double_struck"]
            text = self._raw_group()
            return [_run("".join(table.get(c, c) for c in text), style)]
        if name in {"text", "mathrm", "operatorname", "mathsf", "mathtt"}:
            return [_run(self._raw_group(), style)]
        elements = self._group()
        _restyle(elements, style)
        return elements

    def _fraction(self) -> BaseOxmlElement:
        node = _m("f")
        _sub(node, "fPr")
        for part in ("num", "den"):
            holder = _sub(node, part)
            for child in self._group():
                holder.append(child)
        return node

    def _root(self) -> BaseOxmlElement:
        node = _m("rad")
        props = _sub(node, "radPr")
        degree: list[BaseOxmlElement] = []
        if self._peek() == "[":
            self._next()
            while self._peek() not in {"]", None}:
                degree.extend(self._term())
            if self._peek() == "]":
                self._next()
        if not degree:
            _sub(props, "degHide", val="1")
        holder = _sub(node, "deg")
        for child in degree:
            holder.append(child)
        body = _sub(node, "e")
        for child in self._group():
            body.append(child)
        return node

    def _accent(self, mark: str) -> BaseOxmlElement:
        node = _m("acc")
        props = _sub(node, "accPr")
        _sub(props, "chr", val=mark)
        body = _sub(node, "e")
        for child in self._group():
            body.append(child)
        return node

    def _delimiter(self) -> str:
        token = self._next() or ""
        if token == ".":
            return ""
        if token.startswith("\\"):
            return str(self.data["symbols"].get(token[1:], token[1:]))
        return token

    def _delimited(self) -> BaseOxmlElement:
        begin = self._delimiter()
        inner = self._sequence(stop={"\\right"})
        end = ""
        if self._peek() == "\\right":
            self._next()
            end = self._delimiter()
        return self._delimiters(begin, end, inner)

    @staticmethod
    def _delimiters(
        begin: str, end: str, inner: list[BaseOxmlElement]
    ) -> BaseOxmlElement:
        node = _m("d")
        props = _sub(node, "dPr")
        _sub(props, "begChr", val=begin)
        _sub(props, "endChr", val=end)
        body = _sub(node, "e")
        for child in inner:
            body.append(child)
        return node

    def _environment(self) -> BaseOxmlElement:
        name = self._raw_group()
        rows: list[list[list[BaseOxmlElement]]] = [[[]]]
        while (token := self._peek()) is not None:
            if token == "\\end":
                self._next()
                self._raw_group()
                break
            if token == "&":
                self._next()
                rows[-1].append([])
            elif token == "\\\\":
                self._next()
                rows.append([[]])
            else:
                rows[-1][-1].extend(self._term())
        if rows[-1] == [[]]:
            rows.pop()
        begin, end = self.data["environments"].get(name, ("", ""))
        if name in {
            "matrix",
            "pmatrix",
            "bmatrix",
            "Bmatrix",
            "vmatrix",
            "Vmatrix",
            "array",
        }:
            grid = _m("m")
            _sub(grid, "mPr")
            for row in rows:
                line = _sub(grid, "mr")
                for cell in row:
                    holder = _sub(line, "e")
                    for child in cell:
                        holder.append(child)
            return (
                self._delimiters(begin, end, [grid])
                if (begin or end)
                else grid
            )
        stack = _m("eqArr")
        _sub(stack, "eqArrPr")
        for row in rows:
            holder = _sub(stack, "e")
            for cell in row:
                for child in cell:
                    holder.append(child)
        return (
            self._delimiters(begin, end, [stack]) if (begin or end) else stack
        )


def latex_to_omml(latex: str, *, display: bool) -> BaseOxmlElement:
    """Convert a LaTeX formula to an OMML element.

    Args:
        latex: The formula, without delimiters.
        display: True for a display equation (``<m:oMathPara>``), False
            for inline (``<m:oMath>``).

    Returns:
        The element to append to a ``<w:p>``.
    """
    math = _m("oMath")
    for element in _Parser(latex).parse():
        math.append(element)
    if not display:
        return math
    para = _m("oMathPara")
    para.append(math)
    return para
