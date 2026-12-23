"""The rows and caption of a Markdown table."""

from __future__ import annotations

from epy_export._core._markdown_writers._html_reader import parse_markdown
from epy_export._core._markdown_writers._media_table import read_table


def _table(source: str):
    tokens = parse_markdown(source)
    start = next(i for i, t in enumerate(tokens) if t.type == "table_open")
    end = next(i for i, t in enumerate(tokens) if t.type == "table_close")
    return read_table(tokens[start + 1 : end])


def test_header_alignment_and_cells_are_read() -> None:
    data = _table("| a | b |\n|:--|--:|\n| 1 | 2 |\n")
    assert data.caption is None
    assert [[c.inline.content for c in row] for row in data.rows] == [
        ["a", "b"],
        ["1", "2"],
    ]
    assert [c.header for c in data.rows[0]] == [True, True]
    assert [c.header for c in data.rows[1]] == [False, False]
    assert "left" in data.rows[1][0].align
    assert "right" in data.rows[1][1].align


def test_the_caption_is_read() -> None:
    data = _table("| a |\n|---|\n| 1 |\n\n: Caption text\n")
    assert data.caption is not None
    assert data.caption.content == "Caption text"
