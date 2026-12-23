"""Missing glyphs set in the layout's companion font, and reported (REQ-X7).

The door's glyph plan compares the text with the role font's character
map. A character the role font lacks is wrapped in a span the stylesheet
sets in the companion font and is logged; with no companion, or when the
companion lacks it too, the door refuses and names the character and the
role. Chromium is therefore never left to substitute a glyph on its own.
"""

from __future__ import annotations

import logging
from html import escape
from html.parser import HTMLParser
from typing import Any

from epy_export._core._styles._door import plan_glyphs

__all__ = ["COMPANION_CLASS", "wrap_companion_html", "wrap_companion_text"]

COMPANION_CLASS = "epy-companion"
_LOG = logging.getLogger("epy_export.style")
_RAW_TEXT = frozenset({"script", "style"})


def wrap_companion_text(
    text: str, fonts: Any, role: str
) -> tuple[str, tuple[Any, ...]]:
    """Return ``text`` as escaped HTML with companion runs wrapped.

    Args:
        text: Plain text of one element.
        fonts: The resolved fonts of the layout.
        role: The font role the text is set in.

    Returns:
        The HTML and the substitutions the glyph plan made.

    Raises:
        MissingGlyphError: Naming the character and the role, when neither
            the role's font nor the companion can draw it.
    """
    plan = plan_glyphs(text, fonts, role)
    parts = [
        f'<span class="{COMPANION_CLASS}">{escape(run.text)}</span>'
        if run.companion
        else escape(run.text)
        for run in plan.runs
    ]
    if plan.substitutions:
        _LOG.warning(
            "layout %r: %d character(s) of role %r set in the companion "
            "font %r: %s",
            fonts.layout_id,
            len(plan.substitutions),
            role,
            plan.substitutions[0].companion_asset,
            "".join(sorted({s.char for s in plan.substitutions})),
        )
    return "".join(parts), tuple(plan.substitutions)


class _Wrapper(HTMLParser):
    """Re-emit a fragment, wrapping the text nodes that need the companion."""

    def __init__(self, fonts: Any, role: str) -> None:
        super().__init__(convert_charrefs=True)
        self._fonts = fonts
        self._role = role
        self._raw = 0
        self.out: list[str] = []
        self.substitutions: list[Any] = []

    @staticmethod
    def _tag(tag: str, attrs: list[tuple[str, str | None]], end: str) -> str:
        pairs = "".join(
            f" {name}" if value is None else f' {name}="{escape(value)}"'
            for name, value in attrs
        )
        return f"<{tag}{pairs}{end}>"

    def handle_starttag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self._raw += tag in _RAW_TEXT
        self.out.append(self._tag(tag, attrs, ""))

    def handle_startendtag(
        self, tag: str, attrs: list[tuple[str, str | None]]
    ) -> None:
        self.out.append(self._tag(tag, attrs, " /"))

    def handle_endtag(self, tag: str) -> None:
        self._raw -= tag in _RAW_TEXT
        self.out.append(f"</{tag}>")

    def handle_comment(self, data: str) -> None:
        self.out.append(f"<!--{data}-->")

    def handle_data(self, data: str) -> None:
        if self._raw:
            self.out.append(data)
            return
        html, substitutions = wrap_companion_text(
            data, self._fonts, self._role
        )
        self.out.append(html)
        self.substitutions.extend(substitutions)


def wrap_companion_html(
    fragment: str, fonts: Any, role: str
) -> tuple[str, tuple[Any, ...]]:
    """Return an HTML fragment with companion runs wrapped in its text."""
    wrapper = _Wrapper(fonts, role)
    wrapper.feed(fragment)
    wrapper.close()
    return "".join(wrapper.out), tuple(wrapper.substitutions)
