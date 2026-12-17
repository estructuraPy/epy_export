"""The PowerPoint writer: slides in, a ``.pptx`` out, through python-pptx.

Each slide takes the layout of the reference deck that suits its content,
so the master, fonts and colours of the reference deck apply. What is
native PowerPoint: titles and text in the layout placeholders, bullets and
numbering by paragraph level, tables, pictures, hyperlinks, Office Math,
speaker notes.
"""

from __future__ import annotations

import json
from collections.abc import Mapping, Sequence
from functools import cache
from pathlib import Path
from typing import Any, cast

from markdown_it.token import Token
from PIL import UnidentifiedImageError
from pptx.enum.shapes import PP_PLACEHOLDER
from pptx.oxml.ns import qn
from pptx.presentation import Presentation
from pptx.shapes.autoshape import Shape
from pptx.slide import Slide, SlideLayout
from pptx.text.text import TextFrame
from pptx.util import Emu

from epy_export._core._markdown._media import image_alt, image_source
from epy_export._core._markdown._media_table import TableData
from epy_export._core._markdown._pptx_model import SlideSpec
from epy_export._core._markdown._pptx_text import Format, Pen

__all__ = ["PptxWriter"]

_FILE = (
    Path(__file__).resolve().parents[2]
    / "_config"
    / "_templates"
    / "markdown_pptx.epyson"
)
_EMU_PER_INCH = 914400
Frame = tuple[int, int, int, int]


@cache
def _config() -> Mapping[str, Any]:
    data: Mapping[str, Any] = json.loads(_FILE.read_text(encoding="utf-8"))
    return data


class PptxWriter:
    """Write slides into one python-pptx presentation.

    Args:
        deck: The presentation to fill (its slides are cleared by the
            caller).
        base_dir: Where relative image paths resolve.
        lang: The document language (``en`` or ``es``).
        slide_level: The heading level that starts a slide.
    """

    def __init__(
        self,
        deck: Presentation,
        base_dir: Path | None,
        lang: str,
        slide_level: int,
    ) -> None:
        """Read the declared look and the language tag."""
        self.deck = deck
        self.base_dir = base_dir
        self.config = _config()
        self.lang = lang if lang in self.config["language"] else "en"
        self.language = str(self.config["language"][self.lang])
        self.slide_level = slide_level

    # -- layouts -----------------------------------------

    def _layout(self, key: str) -> SlideLayout:
        name = self.config["layouts"][key]
        for layout in self.deck.slide_layouts:
            if layout.name == name:
                return layout
        raise ValueError(
            f"the reference deck has no slide layout named {name!r}"
        )

    def _title(self, slide: Slide) -> Shape:
        title = slide.shapes.title
        if title is None:
            raise ValueError(
                f"the layout {slide.slide_layout.name!r} of the reference "
                "deck has no title placeholder"
            )
        return title

    def _pen(self, slide: Slide) -> Pen:
        return Pen(slide.part, self.config, self.language)

    # -- title slide -----------------------------------------

    def title_slide(self, metadata: Mapping[str, str]) -> None:
        """Write the title slide from the front matter, if it has any."""
        values = {
            key: metadata.get(key, "")
            for key in ("title", "subtitle", "author", "date")
        }
        if not any(values.values()):
            return
        layout = self._layout("title")
        slide = self.deck.slides.add_slide(layout)
        pen = self._pen(slide)
        title = self._title(slide)
        if values["title"]:
            pen.use(title._element.get_or_add_txBody())
            pen.text(values["title"])
        else:
            title._element.getparent().remove(title._element)
        lines = [values["subtitle"], values["author"]]
        subtitle = slide.placeholders[1]
        if any(lines):
            pen.use(subtitle._element.get_or_add_txBody())
            for line in lines:
                if line:
                    pen.text(line)
        else:
            subtitle._element.getparent().remove(subtitle._element)
        if values["date"]:
            for source in layout.placeholders:
                if source.placeholder_format.type == PP_PLACEHOLDER.DATE:
                    slide.shapes.clone_placeholder(source)
                    date = slide.placeholders[source.placeholder_format.idx]
                    pen.use(date._element.get_or_add_txBody())
                    pen.text(values["date"])

    # -- slides -----------------------------------------

    def slide(self, spec: SlideSpec) -> None:
        """Write one slide."""
        columns = spec.columns
        blocks = list(spec.blocks)
        if len(columns) == 1:
            blocks.extend(columns[0])
            columns = []
        if spec.level and spec.level < self.slide_level:
            layout = self._layout("section")
        elif columns:
            layout = self._layout("two_content")
        else:
            layout = self._layout("content")
        slide = self.deck.slides.add_slide(layout)
        title = self._title(slide)
        if spec.title is None:
            title._element.getparent().remove(title._element)
        else:
            pen = self._pen(slide)
            pen.use(title._element.get_or_add_txBody())
            pen.line(spec.title.children or [])
        if columns:
            head = blocks + columns[0]
            tail = [token for column in columns[1:] for token in column]
            regions = [(1, head), (2, tail)]
        else:
            regions = [(1, blocks)]
        for index, tokens in regions:
            self._fill(slide, index, tokens)
        if spec.notes:
            frame = cast(TextFrame, slide.notes_slide.notes_text_frame)
            frame.text = "\n".join(spec.notes)

    def notes_slide(self, notes: Mapping[int, Sequence[Token]]) -> None:
        """Write the footnotes on a last slide."""
        if not notes:
            return
        slide = self.deck.slides.add_slide(self._layout("content"))
        title = self._title(slide)
        pen = self._pen(slide)
        pen.use(title._element.get_or_add_txBody())
        pen.text(str(self.config["notes_title"][self.lang]))
        body = slide.placeholders[1]
        pen.use(body._element.get_or_add_txBody())
        for number, tokens in notes.items():
            pen.numbered(number, tokens)

    # -- regions -----------------------------------------

    def _fill(self, slide: Slide, index: int, tokens: Sequence[Token]) -> None:
        """Write ``tokens`` into placeholder ``index`` and around it."""
        holder = slide.placeholders[index]
        pen = self._pen(slide)
        pen.use(holder._element.get_or_add_txBody())
        pen.blocks(tokens)
        frame: Frame = (
            int(holder.left),
            int(holder.top),
            int(holder.width),
            int(holder.height),
        )
        body = holder._element.get_or_add_txBody()
        has_text = body.find(qn("a:p")) is not None
        extras = pen.placed.tables or pen.placed.pictures
        if not has_text:
            holder._element.getparent().remove(holder._element)
        elif extras:
            share = float(self.config["table"]["text_share"])
            left, top, width, height = frame
            cut = round(height * share)
            holder.left, holder.top = Emu(left), Emu(top)
            holder.width, holder.height = Emu(width), Emu(cut)
            frame = (left, top + cut, width, height - cut)
        self._place(slide, pen.placed.tables, pen.placed.pictures, frame)

    def _place(
        self,
        slide: Slide,
        tables: Sequence[TableData],
        pictures: Sequence[Token],
        frame: Frame,
    ) -> None:
        count = len(tables) + len(pictures)
        if not count:
            return
        left, top, width, height = frame
        cell = height // count
        row = 0
        for table in tables:
            self._table(slide, table, (left, top + row * cell, width, cell))
            row += 1
        for picture in pictures:
            self._picture(
                slide, picture, (left, top + row * cell, width, cell)
            )
            row += 1

    def _table(self, slide: Slide, data: TableData, frame: Frame) -> None:
        left, top, width, height = frame
        rows = data.rows
        row_height = round(
            float(self.config["table"]["row_height_in"]) * _EMU_PER_INCH
        )
        row_height = min(row_height, height // len(rows))
        shape = slide.shapes.add_table(
            len(rows),
            len(rows[0]),
            Emu(left),
            Emu(top),
            Emu(width),
            Emu(row_height * len(rows)),
        )
        table = shape.table
        table.first_row = any(item.header for item in rows[0])
        pen = self._pen(slide)
        for r, row in enumerate(rows):
            table.rows[r].height = Emu(row_height)
            for c, item in enumerate(row):
                pen.use(table.cell(r, c)._tc.get_or_add_txBody())
                pen.cell(item.inline, header=item.header, align=item.align)

    def _picture(self, slide: Slide, token: Token, frame: Frame) -> None:
        left, top, width, height = frame
        look = self.config["image"]
        caption = token.children or []
        alt = image_alt(token)
        room = round(height * float(look["caption_share"])) if alt else 0
        source = image_source(str(token.attrs.get("src", "")), self.base_dir)
        pen = self._pen(slide)
        if source is None:
            box = slide.shapes.add_textbox(
                Emu(left), Emu(top), Emu(width), Emu(height)
            )
            pen.use(box._element.get_or_add_txBody())
            pen.text(
                f"[{alt}]" if alt else "",
                align="ctr",
                fmt=Format(italic=True),
            )
            return
        try:
            shape = slide.shapes.add_picture(source, Emu(0), Emu(0))
        except UnidentifiedImageError as error:
            raise ValueError(
                f"image {token.attrs.get('src')!r} is not a format "
                f"PowerPoint embeds: {error}"
            ) from error
        scale = min(width / shape.width, (height - room) / shape.height)
        shape.width = Emu(round(shape.width * scale))
        shape.height = Emu(round(shape.height * scale))
        shape.left = Emu(left + (width - shape.width) // 2)
        shape.top = Emu(top + (height - room - shape.height) // 2)
        if alt:
            box = slide.shapes.add_textbox(
                Emu(left), Emu(top + height - room), Emu(width), Emu(room)
            )
            pen.use(box._element.get_or_add_txBody())
            pen.line(
                caption,
                Format(size=round(look["caption_pt"] * 100)),
                align="ctr",
            )
