"""Block rules of the Pandoc dialect that markdown-it does not have.

Two block constructs are added to the parser: fenced divs
(``::: {.class}`` ... ``:::``, nestable) and grid tables
(``+---+---+``). Both build the same tokens a built-in construct would,
so the renderer needs no special case for where a table came from.
"""

from __future__ import annotations

import re

from markdown_it import MarkdownIt
from markdown_it.rules_block import StateBlock

from epy_export._core._markdown_writers._html_attrs import Attrs, parse_attrs

__all__ = ["div_attrs", "install"]

_DIV_OPEN = re.compile(r"^:{3,}\s*(?P<spec>\{[^}]*\}|[\w-]+)\s*:*\s*$")
_DIV_CLOSE = re.compile(r"^:{3,}\s*$")
_FENCE = re.compile(r"^\s*(```|~~~)")
_BORDER = re.compile(r"^\+(?::?[-=]+:?\+)+$")
_ROW = re.compile(r"^[|+].*[|+]$")


def div_attrs(attrs: Attrs) -> dict[str, str | int | float]:
    """Return the HTML attributes of a div: ``width`` becomes a style."""
    out: dict[str, str | int | float] = {}
    if attrs.ident:
        out["id"] = attrs.ident
    if attrs.classes:
        out["class"] = " ".join(attrs.classes)
    style: list[str] = []
    for key, value in attrs.pairs:
        if key in {"width", "height"}:
            style.append(f"{key}:{value};")
        else:
            out[key] = value
    if style:
        out["style"] = "".join(style)
    return out


def _line(state: StateBlock, index: int) -> str:
    start = state.bMarks[index] + state.tShift[index]
    return state.src[start : state.eMarks[index]]


def _div_spec(text: str) -> Attrs | None:
    match = _DIV_OPEN.match(text)
    if match is None:
        return None
    spec = match.group("spec")
    if spec.startswith("{"):
        return parse_attrs(spec[1:-1])
    return Attrs(classes=(spec,))


def _div(
    state: StateBlock, start_line: int, end_line: int, silent: bool
) -> bool:
    """Read a fenced div and the blocks inside it."""
    attrs = _div_spec(_line(state, start_line))
    if attrs is None:
        return False
    depth = 0
    in_code = False
    next_line = start_line + 1
    closed = False
    while next_line < end_line:
        text = _line(state, next_line)
        if _FENCE.match(text):
            in_code = not in_code
        elif not in_code:
            if _DIV_CLOSE.match(text):
                if depth == 0:
                    closed = True
                    break
                depth -= 1
            elif _div_spec(text) is not None:
                depth += 1
        next_line += 1
    if silent:
        return True
    old_parent = state.parentType
    old_max = state.lineMax
    state.parentType = "div"
    state.lineMax = next_line
    opened = state.push("div_open", "div", 1)
    opened.block = True
    opened.map = [start_line, next_line]
    opened.attrs = div_attrs(attrs)
    opened.meta = {"attrs": attrs}
    state.md.block.tokenize(state, start_line + 1, next_line)
    closing = state.push("div_close", "div", -1)
    closing.block = True
    state.parentType = old_parent
    state.lineMax = old_max
    state.line = next_line + (1 if closed else 0)
    return True


def _cells(line: str, bounds: list[int]) -> list[str] | None:
    """Cut one grid line at the column borders, or ``None`` on a span."""
    pieces: list[str] = []
    for left, right in zip(bounds, bounds[1:], strict=False):
        if (
            len(line) <= right
            or line[left] not in "|+"
            or line[right] not in "|+"
        ):
            return None
        pieces.append(line[left + 1 : right])
    return pieces


def _row_cells(lines: list[list[str]]) -> list[str]:
    """Join the text lines of each column of one grid row."""
    return [
        "\n".join(part.strip() for part in col if part.strip())
        for col in zip(*lines, strict=True)
    ]


def _align(border: str, bounds: list[int]) -> list[str]:
    out: list[str] = []
    for left, right in zip(bounds, bounds[1:], strict=False):
        cell = border[left + 1 : right]
        starts = cell.startswith(":")
        ends = cell.endswith(":")
        out.append(
            "center"
            if starts and ends
            else "left"
            if starts
            else "right"
            if ends
            else ""
        )
    return out


def _grid_table(
    state: StateBlock, start_line: int, end_line: int, silent: bool
) -> bool:
    """Read a Pandoc grid table (cells hold inline text only)."""
    if state.sCount[start_line] - state.blkIndent >= 4:
        return False
    first = _line(state, start_line).rstrip()
    if not _BORDER.match(first):
        return False
    lines: list[str] = [first]
    index = start_line + 1
    while index < end_line:
        text = _line(state, index).rstrip()
        if not _ROW.match(text):
            break
        lines.append(text)
        index += 1
    bounds = [i for i, c in enumerate(first) if c == "+"]
    if len(lines) < 3 or not _BORDER.match(lines[-1]):
        return False
    rows: list[list[str]] = []
    header_rows = 0
    current: list[list[str]] = []
    aligns = _align(first, bounds)
    for text in lines[1:]:
        if _BORDER.match(text):
            if current:
                rows.append(_row_cells(current))
                current = []
            if "=" in text:
                header_rows = len(rows)
                aligns = _align(text, bounds)
            continue
        cells = _cells(text, bounds)
        if cells is None:
            return False
        current.append(cells)
    widths = [
        right - left for left, right in zip(bounds, bounds[1:], strict=False)
    ]
    state.line = start_line + len(lines)
    opened = state.push("table_open", "table", 1)
    opened.map = [start_line, state.line]
    opened.meta = {"widths": widths}
    for group, tag in ((rows[:header_rows], "th"), (rows[header_rows:], "td")):
        if not group:
            continue
        section = "thead" if tag == "th" else "tbody"
        state.push(f"{section}_open", section, 1)
        for row in group:
            state.push("tr_open", "tr", 1)
            for column, content in enumerate(row):
                cell = state.push(f"{tag}_open", tag, 1)
                if aligns[column]:
                    cell.attrs = {"style": f"text-align:{aligns[column]}"}
                inline = state.push("inline", "", 0)
                inline.content = content
                inline.children = []
                state.push(f"{tag}_close", tag, -1)
            state.push("tr_close", "tr", -1)
        state.push(f"{section}_close", section, -1)
    state.push("table_close", "table", -1)
    return True


def install(md: MarkdownIt) -> None:
    """Register the block rules on ``md``."""
    alt = ["paragraph", "reference", "blockquote", "list"]
    md.block.ruler.before("fence", "fenced_div", _div, {"alt": alt})
    md.block.ruler.before("table", "grid_table", _grid_table)
