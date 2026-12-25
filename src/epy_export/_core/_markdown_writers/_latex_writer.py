r"""The LaTeX writer: tokens in, the body of a LaTeX document out.

It reads the token stream the HTML and Word writers read, so a document
has the same structure in all three. The result is a body (no
``\documentclass``, no ``\begin{document}``); the caller owns the
preamble and adds :data:`SUPPORT_PREAMBLE`, which defines what the body
uses beyond standard packages.
"""

from __future__ import annotations

import re
from collections.abc import Sequence
from itertools import accumulate
from pathlib import Path
from urllib.parse import unquote

from markdown_it.token import Token

from epy_export._core._markdown_writers._cite_formatter import (
    BibliographyRow,
    Run,
)
from epy_export._core._markdown_writers._latex_text import (
    escape,
    escape_url,
    image_options,
)

__all__ = ["SUPPORT_PREAMBLE", "LatexWriter"]

SUPPORT_PREAMBLE = r"""\usepackage{amsmath,amssymb}
\usepackage{graphicx}
\usepackage{booktabs}
\usepackage{longtable}
\usepackage{array}
\usepackage[normalem]{ulem}
\usepackage{hyperref}
\usepackage{xurl}
\usepackage{fvextra}
\setlength{\emergencystretch}{3em}
\newenvironment{epyreferences}[1]
 {\begin{list}{}{\setlength{\itemindent}{0pt}\setlength{\leftmargin}{0pt}%
  \setlength{\parsep}{0pt}\setlength{\itemsep}{0.5\baselineskip}%
  \ifodd #1 \setlength{\leftmargin}{1.5em}\setlength{\itemindent}{-1.5em}\fi}}
 {\end{list}}"""

_PAGE_BREAK = re.compile(r'class="[^"]*page-break')
_BR = re.compile(r"^<br\s*/?>$", re.IGNORECASE)
_HEADINGS = (
    "section",
    "subsection",
    "subsubsection",
    "paragraph",
    "subparagraph",
    "subparagraph",
)
_COUNTERS = ("enumi", "enumii", "enumiii", "enumiv")
_ALIGN = {"left": "raggedright", "right": "raggedleft", "center": "centering"}
_LABEL = re.compile(r"[^\w.:-]")


def _end(tokens: Sequence[Token], start: int) -> int:
    """Return the index of the token closing the one at ``start``."""
    depths = accumulate(token.nesting for token in tokens[start:])
    return start + next(i for i, depth in enumerate(depths) if depth == 0)


def _item(text: str) -> str:
    r"""Return one ``\item``; a leading ``[`` stays out of its option."""
    guard = "{}" if text.startswith("[") else ""
    return f"\\item {guard}{text}\n"


def _label(name: str) -> str:
    return _LABEL.sub("-", name)


def _runs(runs: Sequence[Run]) -> str:
    out: list[str] = []
    for run in runs:
        text = escape(run.text)
        if run.italic:
            text = rf"\emph{{{text}}}"
        if run.bold:
            text = rf"\textbf{{{text}}}"
        if run.sup:
            text = rf"\textsuperscript{{{text}}}"
        if run.href:
            text = rf"\href{{{escape_url(run.href)}}}{{{text}}}"
        out.append(text)
    return "".join(out)


class LatexWriter:
    """Write one token stream as the body of a LaTeX document.

    Args:
        tokens: The token stream of the Markdown source.
        base_dir: Where relative image paths resolve.
    """

    def __init__(self, tokens: Sequence[Token], base_dir: Path | None) -> None:
        """Index the footnotes of ``tokens``."""
        self.tokens = list(tokens)
        self.base_dir = base_dir
        self.enum_depth = 0
        self.notes: dict[int, list[Token]] = {}
        index = 0
        while index < len(self.tokens):
            if self.tokens[index].type == "footnote_open":
                end = _end(self.tokens, index)
                number = self.tokens[index].meta["id"] + 1
                self.notes[number] = self.tokens[index + 1 : end]
                index = end
            index += 1

    def render(self) -> str:
        """Return the LaTeX body."""
        return self._blocks(self.tokens).strip() + "\n"

    # -- blocks -----------------------------------------

    def _blocks(self, tokens: Sequence[Token]) -> str:
        out: list[str] = []
        index = 0
        while index < len(tokens):
            handler = getattr(self, f"_b_{tokens[index].type}", None)
            if handler is None:
                index += 1
                continue
            text, index = handler(tokens, index)
            out.append(text)
        return "".join(out)

    def _inner(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[list[Token], int]:
        end = _end(tokens, index)
        return list(tokens[index + 1 : end]), end

    def _b_heading_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        token = tokens[index]
        level = int(token.tag[1])
        classes = str(token.attrs.get("class", "")).split()
        star = "*" if "unnumbered" in classes else ""
        title = self._inline(tokens[index + 1].children or [])
        ident = str(token.attrs.get("id", ""))
        label = rf"\label{{{_label(ident)}}}" if ident else ""
        command = _HEADINGS[level - 1]
        return rf"\{command}{star}{{{title}}}{label}" + "\n\n", index + 3

    def _b_paragraph_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        text = self._inline(tokens[index + 1].children or [])
        tail = "\n" if tokens[index].hidden else "\n\n"
        return text + tail, index + 3

    def _b_figure(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        token = tokens[index]
        image = (token.children or [])[0]
        caption = self._inline(image.children or [])
        ident = str(token.attrs.get("id", ""))
        label = rf"\label{{{_label(ident)}}}" if ident else ""
        return (
            "\\begin{figure}\n\\centering\n"
            f"{self._picture(image)}\n"
            f"\\caption{{{caption}}}{label}\n\\end{{figure}}\n\n",
            index + 1,
        )

    def _b_fence(self, tokens: Sequence[Token], index: int) -> tuple[str, int]:
        token = tokens[index]
        info = token.info.strip()
        if info.startswith("{="):
            raw = info[2:].rstrip("}").strip()
            return (token.content if raw == "latex" else ""), index + 1
        body = token.content.removesuffix("\n")
        return (
            "\\begin{Verbatim}[breaklines,breakanywhere]\n"
            f"{body}\n\\end{{Verbatim}}\n\n",
            index + 1,
        )

    def _b_hr(self, tokens: Sequence[Token], index: int) -> tuple[str, int]:
        return (
            "\\begin{center}\\rule{0.5\\linewidth}{0.5pt}\\end{center}\n\n",
            index + 1,
        )

    def _b_html_block(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        if _PAGE_BREAK.search(tokens[index].content):
            return "\\newpage\n\n", index + 1
        return "", index + 1

    def _b_blockquote_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        inner, end = self._inner(tokens, index)
        body = self._blocks(inner).strip()
        return f"\\begin{{quote}}\n{body}\n\\end{{quote}}\n\n", end + 1

    def _list(
        self, tokens: Sequence[Token], index: int, name: str
    ) -> tuple[str, int]:
        inner, end = self._inner(tokens, index)
        start = int(tokens[index].attrs.get("start", 1))
        ordered = name == "enumerate"
        self.enum_depth += ordered
        depth = self.enum_depth
        items: list[str] = []
        position = 0
        while position < len(inner):
            item_end = _end(inner, position)
            item = inner[position]
            body = self._blocks(inner[position + 1 : item_end]).strip()
            mark = ""
            if item.meta and "task" in item.meta:
                mark = r"$\boxtimes$ " if item.meta["task"] else r"$\square$ "
            items.append(_item(f"{mark}{body}"))
            position = item_end + 1
        self.enum_depth -= ordered
        counter = ""
        if ordered and start != 1:
            counter = (
                f"\\setcounter{{{_COUNTERS[min(depth, 4) - 1]}}}"
                f"{{{start - 1}}}\n"
            )
        return (
            f"\\begin{{{name}}}\n{counter}{''.join(items)}\\end{{{name}}}\n\n",
            end + 1,
        )

    def _b_bullet_list_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        return self._list(tokens, index, "itemize")

    def _b_ordered_list_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        return self._list(tokens, index, "enumerate")

    def _b_dl_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        inner, end = self._inner(tokens, index)
        out = ["\\begin{description}\n"]
        position = 0
        while position < len(inner):
            token = inner[position]
            if token.type == "dt_open":
                term = self._inline(inner[position + 1].children or [])
                out.append(f"\\item[{term}]\n")
                position += 3
            else:
                close = _end(inner, position)
                out.append(self._blocks(inner[position + 1 : close]).strip())
                out.append("\n")
                position = close + 1
        out.append("\\end{description}\n\n")
        return "".join(out), end + 1

    def _b_div_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        inner, end = self._inner(tokens, index)
        classes = str(tokens[index].attrs.get("class", "")).split()
        if "page-break" in classes:
            return "\\newpage\n\n", end + 1
        body = self._blocks(inner)
        if "callout-title" in classes:
            return rf"\textbf{{{body.strip()}}}" + "\n\n", end + 1
        return body, end + 1

    def _b_table_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        inner, end = self._inner(tokens, index)
        caption = ""
        head: list[list[str]] = []
        body: list[list[str]] = []
        aligns: list[str] = []
        position = 0
        in_head = False
        while position < len(inner):
            token = inner[position]
            if token.type == "caption_open":
                caption = self._inline(inner[position + 1].children or [])
            elif token.type == "thead_open":
                in_head = True
            elif token.type == "thead_close":
                in_head = False
            elif token.type == "tr_open":
                close = _end(inner, position)
                row: list[str] = []
                cell = position + 1
                while cell < close:
                    cell_end = _end(inner, cell)
                    if len(head) + len(body) == 0:
                        style = str(inner[cell].attrs.get("style", ""))
                        aligns.append(
                            style.removeprefix("text-align:").strip()
                        )
                    row.append(self._inline(inner[cell + 1].children or []))
                    cell = cell_end + 1
                (head if in_head else body).append(row)
                position = close
            position += 1
        meta = tokens[index].meta
        widths = meta.get("widths") if meta else None
        return self._table(caption, head, body, aligns, widths), end + 1

    def _table(
        self,
        caption: str,
        head: list[list[str]],
        body: list[list[str]],
        aligns: list[str],
        widths: Sequence[int] | None,
    ) -> str:
        if widths:
            total = sum(widths)
            spec = "".join(
                rf">{{\{_ALIGN.get(a, 'raggedright')}\arraybackslash}}"
                rf"p{{\dimexpr {w / total:.4f}\linewidth-2\tabcolsep\relax}}"
                for a, w in zip(aligns, widths, strict=True)
            )
        else:
            spec = "".join(
                {"right": "r", "center": "c"}.get(a, "l") for a in aligns
            )
        out = [f"\\begin{{longtable}}[]{{@{{}}{spec}@{{}}}}\n"]
        if caption:
            out.append(f"\\caption{{{caption}}}\\tabularnewline\n")
        out.append("\\toprule\n")
        if head:
            for row in head:
                out.append(" & ".join(row) + " \\\\\n")
            out.append("\\midrule\n\\endhead\n")
        for row in body:
            out.append(" & ".join(row) + " \\\\\n")
        out.append("\\bottomrule\n\\end{longtable}\n\n")
        return "".join(out)

    def _b_bibliography(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        meta = tokens[index].meta
        rows: Sequence[BibliographyRow] = meta["rows"]
        hang = 1 if meta["hanging"] else 0
        out = [f"\\begin{{epyreferences}}{{{hang}}}\n"]
        for row in rows:
            label = f"{escape(row.label)} " if row.label else ""
            out.append(_item(f"{label}{_runs(row.runs)}"))
        out.append("\\end{epyreferences}\n\n")
        return "".join(out), index + 1

    def _b_footnote_block_open(
        self, tokens: Sequence[Token], index: int
    ) -> tuple[str, int]:
        return "", _end(tokens, index) + 1

    # -- inline -----------------------------------------

    def _picture(self, token: Token) -> str:
        src = unquote(str(token.attrs.get("src", "")))
        if self.base_dir is not None and not Path(src).is_absolute():
            found = self.base_dir / src
            if found.is_file():
                src = found.resolve().as_posix()
        options = image_options(
            str(token.attrs["width"]) if "width" in token.attrs else None,
            str(token.attrs["height"]) if "height" in token.attrs else None,
        )
        return rf"\includegraphics[{options}]{{{src}}}"

    def _note(self, token: Token) -> str:
        body = self._blocks(self.notes[token.meta["id"] + 1]).strip()
        return rf"\footnote{{{body}}}"

    def _inline(self, children: Sequence[Token]) -> str:
        out: list[str] = []
        closers: list[str] = []
        opening = {
            "em_open": r"\emph{",
            "strong_open": r"\textbf{",
            "s_open": r"\sout{",
            "script_sub_open": r"\textsubscript{",
            "script_sup_open": r"\textsuperscript{",
        }
        for child in children:
            kind = child.type
            if kind == "text":
                out.append(escape(child.content))
            elif kind == "softbreak":
                out.append("\n")
            elif kind == "hardbreak":
                out.append("\\\\\n")
            elif kind in opening:
                out.append(opening[kind])
                closers.append("}")
            elif kind in {
                "em_close",
                "strong_close",
                "s_close",
                "script_sub_close",
                "script_sup_close",
                "link_close",
                "span_close",
            }:
                out.append(closers.pop())
            elif kind == "code_inline":
                raw = child.meta.get("raw") if child.meta else None
                if raw is None:
                    out.append(rf"\texttt{{{escape(child.content)}}}")
                elif raw == "latex":
                    out.append(child.content)
            elif kind == "link_open":
                href = str(child.attrs.get("href", ""))
                if href.startswith("#"):
                    out.append(rf"\hyperref[{_label(href[1:])}]{{")
                else:
                    out.append(rf"\href{{{escape_url(href)}}}{{")
                closers.append("}")
            elif kind == "image":
                out.append(self._picture(child))
            elif kind == "math_inline":
                out.append(f"${child.content}$")
            elif kind == "math_display":
                out.append(f"\\[{child.content}\\]")
            elif kind == "footnote_ref":
                out.append(self._note(child))
            elif kind == "cite":
                runs = child.meta.get("runs")
                out.append(
                    _runs(runs) if runs is not None else escape(child.content)
                )
            elif kind == "span_open":
                ident = str(child.attrs.get("id", ""))
                if ident:
                    out.append(rf"\hypertarget{{{_label(ident)}}}{{")
                    closers.append("}")
                else:
                    closers.append("")
            elif kind == "html_inline" and _BR.match(child.content.strip()):
                out.append("\\\\\n")
        return "".join(out)
