"""The rows of a Markdown table, read from its token stream.

The Word and PowerPoint writers lay a table out differently but read the
same cells, so the reading lives here once.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import accumulate

from markdown_it.token import Token

__all__ = ["Cell", "TableData", "read_table"]


@dataclass(frozen=True)
class Cell:
    """One table cell.

    Attributes:
        inline: The ``inline`` token holding the cell text.
        header: Whether the cell is in the header row.
        align: The ``style`` attribute of the cell (its alignment).
    """

    inline: Token
    header: bool
    align: str


@dataclass(frozen=True)
class TableData:
    """The caption and the rows of one table.

    Attributes:
        caption: The caption's ``inline`` token, or ``None``.
        rows: The rows, each a list of cells.
    """

    caption: Token | None
    rows: list[list[Cell]]


def _end(tokens: Sequence[Token], start: int) -> int:
    depths = accumulate(token.nesting for token in tokens[start:])
    return start + next(i for i, depth in enumerate(depths) if depth == 0)


def read_table(body: Sequence[Token]) -> TableData:
    """Read the tokens between ``table_open`` and ``table_close``.

    Args:
        body: The tokens inside the table, without its open and close.

    Returns:
        The caption and the rows.
    """
    caption = next(
        (
            token
            for k, token in enumerate(body)
            if k > 0 and body[k - 1].type == "caption_open"
        ),
        None,
    )
    rows: list[list[Cell]] = []
    position = 0
    in_head = False
    while position < len(body):
        token = body[position]
        if token.type == "thead_open":
            in_head = True
        elif token.type == "thead_close":
            in_head = False
        elif token.type == "tr_open":
            row: list[Cell] = []
            close = _end(body, position)
            cell = position + 1
            while cell < close:
                cell_end = _end(body, cell)
                align = str(body[cell].attrs.get("style", ""))
                row.append(Cell(body[cell + 1], in_head, align))
                cell = cell_end + 1
            rows.append(row)
            position = close
        position += 1
    return TableData(caption, rows)
