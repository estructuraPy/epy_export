"""The big-number device of a callout, for a layout that declares it.

A flow format (the magazine) sets the first number of a callout of a
chosen kind (``composition.big_number.kinds``) large, with the callout
title as its label. Only an identity that declares
``decorations.flow.big_number`` takes the device: the stylesheet rules
live in ``_composition``; this module marks the number in the document
HTML so those rules can reach it, and leaves every other document alone.
"""

from __future__ import annotations

import re
from html.parser import HTMLParser

from epy_export._core._styles import _door
from epy_export._core._styles._reader import StyleReader

__all__ = ["BIG_NUMBER_CLASS", "big_number_kinds", "mark_big_numbers"]

BIG_NUMBER_CLASS = "epy-big-number"
_NUMBER = re.compile(r"\d+[,.]?\d*")
_DEVICE = "decorations.flow.big_number"


def big_number_kinds(identity_id: str, format_id: str) -> tuple[str, ...]:
    """Return the callout kinds that get the device, or ``()`` for none.

    Args:
        identity_id: A layout id.
        format_id: A document profile id.

    Returns:
        The kinds the page format names, when the identity declares the
        device and the format composes one; an empty tuple otherwise.
    """
    style = _door.compose_style(
        _door.load_layout(identity_id), _door.load_document_profile(format_id)
    )
    reader = StyleReader(style)
    if reader.maybe(_DEVICE) is None:
        return ()
    if reader.maybe("composition.big_number") is None:
        return ()
    return tuple(reader.get("composition.big_number.kinds"))


class _Marker(HTMLParser):
    """Re-emit a document, wrapping the first number of a marked callout."""

    def __init__(self, kinds: tuple[str, ...]) -> None:
        super().__init__(convert_charrefs=False)
        self._classes = {f"callout-{kind}" for kind in kinds}
        self.out: list[str] = []
        self._depth = 0
        self._callout_depth: int | None = None
        self._title_depth: int | None = None
        self._done = False

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self.out.append(self.get_starttag_text() or "")
        if tag != "div":
            return
        self._depth += 1
        classes = set((dict(attrs).get("class") or "").split())
        if self._callout_depth is None and classes & self._classes:
            self._callout_depth = self._depth
            self._done = False
        elif self._callout_depth is not None and "callout-title" in classes:
            self._title_depth = self._depth

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self.out.append(self.get_starttag_text() or "")

    def handle_endtag(self, tag: str) -> None:
        self.out.append(f"</{tag}>")
        if tag != "div":
            return
        if self._title_depth == self._depth:
            self._title_depth = None
        if self._callout_depth == self._depth:
            self._callout_depth = None
        self._depth -= 1

    def handle_data(self, data: str) -> None:
        marked = (
            self._callout_depth is not None
            and self._title_depth is None
            and not self._done
        )
        found = _NUMBER.search(data) if marked else None
        if found is None:
            self.out.append(data)
            return
        self._done = True
        self.out.append(
            f"{data[: found.start()]}"
            f'<span class="{BIG_NUMBER_CLASS}">{found.group()}</span>'
            f"{data[found.end() :]}"
        )

    def handle_entityref(self, name: str) -> None:
        self.out.append(f"&{name};")

    def handle_charref(self, name: str) -> None:
        self.out.append(f"&#{name};")

    def handle_comment(self, data: str) -> None:
        self.out.append(f"<!--{data}-->")

    def handle_decl(self, decl: str) -> None:
        self.out.append(f"<!{decl}>")

    def handle_pi(self, data: str) -> None:
        self.out.append(f"<?{data}>")


def mark_big_numbers(html: str, identity_id: str, format_id: str) -> str:
    """Wrap the first number of each big-number callout in ``html``.

    Args:
        html: The document HTML; a callout is a ``div`` of class
            ``callout-<kind>`` whose title is a ``div`` of class
            ``callout-title``.
        identity_id: A layout id.
        format_id: A document profile id.

    Returns:
        ``html`` with the number wrapped in ``span.epy-big-number`` for
        each callout of a kind the format names, when the identity declares
        the device; ``html`` itself, byte for byte, otherwise.
    """
    kinds = big_number_kinds(identity_id, format_id)
    if not kinds:
        return html
    marker = _Marker(kinds)
    marker.feed(html)
    marker.close()
    return "".join(marker.out)
