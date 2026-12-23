"""The CSS variables and Qt palette of a theme, from an identity or a user.

Reports, slides and papers each turn an identity of ``epy_docs`` into the
same ``css_vars`` and ``qt_palette`` and then add what is their own (a
heading ramp, slide roles, embedded font faces). The shared part is built
here once; the caller supplies the CSS font weights, because they are the
caller's own vocabulary (a slide deck names them in its treatments).
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any, Protocol

from epy_export._core._styles._chrome import (
    callout_colours,
    contrast_text,
    rgb_to_hex,
)

__all__ = [
    "CSS_WEIGHTS",
    "ThemeVars",
    "font_stack",
    "identity_colours",
    "identity_theme_vars",
    "user_theme_vars",
]

class _HasFamily(Protocol):
    """A resolved font: only its CSS family name is read here."""

    @property
    def family(self) -> str:
        """The CSS family name."""
        ...


#: Layout weight name to CSS ``font-weight``.
CSS_WEIGHTS: dict[str, str] = {"regular": "400", "bold": "700"}


@dataclass(frozen=True)
class ThemeVars:
    """What a theme is built from.

    Attributes:
        css_vars: ``--name`` (without dashes) to CSS value.
        qt_palette: ``QPalette.ColorRole`` name to ``#RRGGBB``.
    """

    css_vars: dict[str, str]
    qt_palette: dict[str, str]


def font_stack(name: str, fallback: str | None) -> str:
    """Build a CSS ``font-family`` value from a family and its fallback."""
    return f'"{name}", {fallback}' if fallback else f'"{name}"'


def identity_colours(layout: Mapping[str, Any]) -> dict[str, str]:
    """Return an identity's palette as ``#RRGGBB`` by name (no series)."""
    return {
        name: rgb_to_hex(value)
        for name, value in layout["palette"].items()
        if name != "series"
    }


def identity_theme_vars(
    layout: Mapping[str, Any],
    fonts: Mapping[str, _HasFamily],
    weights: Mapping[str, str],
) -> ThemeVars:
    """Build the variables and the Qt palette of one identity.

    Args:
        layout: The identity's layout (palette, type scale, headings,
            callouts).
        fonts: Font role (``body``, ``heading``, ``table``, ``code``) to
            the font resolved for it (anything with a ``family``).
        weights: Layout weight name (``regular``, ``bold``) to CSS weight.

    Returns:
        The variables and the palette.
    """
    c = identity_colours(layout)
    page, ink = c["page"], c["ink"]
    scale = layout["type_scale"]
    heads = layout["headings"]
    css_vars: dict[str, str] = {
        "fg": ink,
        "fg-muted": c["ink_muted"],
        "bg": page,
        "bg-soft": c["code_fill"],
        "bg-stripe": c["table_stripe"],
        "bg-quote": c["code_fill"],
        "border": c["table_rule"],
        "border-soft": c["rule"],
        "link": c["link"],
        "link-hover": c["h2"],
        "mark-bg": c["accent"],
        "kbd-bg": c["code_fill"],
        "heading-color": c["h1"],
        "heading-rule": c["accent"],
        "quote-rule": c["link"],
        "table-header-bg": c["table_head_fill"],
        "table-header-text": c["table_head_ink"],
        "code-bg": c["code_fill"],
        "code-fg": c["code_ink"],
        "font-family-text": f'"{fonts["body"].family}"',
        "font-family-headings": f'"{fonts["heading"].family}"',
        "font-family-table": f'"{fonts["table"].family}"',
        "font-family-code": f'"{fonts["code"].family}"',
        "body-size": f"{float(scale['body']['size_pt']):g}pt",
        "body-weight": weights["regular"],
        "caption-size": f"{float(scale['caption']['size_pt']):g}pt",
    }
    for level in ("h1", "h2", "h3", "h4"):
        css_vars[f"{level}-size"] = f"{float(scale[level]['size_pt']):g}pt"
        css_vars[f"{level}-weight"] = weights[heads[level]["weight"]]
    css_vars.update(callout_colours(layout["callouts"], page))
    qt_palette = {
        "Window": page,
        "WindowText": ink,
        "Base": page,
        "AlternateBase": c["code_fill"],
        "Text": ink,
        "PlaceholderText": c["ink_muted"],
        "Button": c["code_fill"],
        "ButtonText": ink,
        "Highlight": c["link"],
        "HighlightedText": contrast_text(c["link"]),
        "ToolTipBase": ink,
        "ToolTipText": page,
        "Link": c["link"],
        "LinkVisited": c["h2"],
    }
    return ThemeVars(css_vars=css_vars, qt_palette=qt_palette)


def user_theme_vars(
    palette: Mapping[str, str],
    typography: Mapping[str, Any] | None,
    callouts: Mapping[str, Mapping[str, str]] | None,
    base: Mapping[str, str],
) -> ThemeVars:
    """Build the variables and the Qt palette of a stored user theme.

    A user theme is the identity it carries plus its own colours and, when
    it stores them, its own fonts, type scale and callouts. Whatever it
    does not store stays the identity's.

    Args:
        palette: The eight colours (``surface``, ``text``, ``muted``,
            ``border``, ``surface_alt``, ``primary``, ``accent``...).
        typography: The optional typography block.
        callouts: The optional callouts block, by kind.
        base: The ``css_vars`` of the identity the theme carries.

    Returns:
        The variables and the palette.
    """
    page, ink, muted = palette["surface"], palette["text"], palette["muted"]
    border, soft = palette["border"], palette["surface_alt"]
    primary, accent = palette["primary"], palette["accent"]
    heading = (typography or {}).get("heading_color") or primary
    mark = (typography or {}).get("mark_color") or accent
    css_vars = dict(base)
    css_vars.update(
        {
            "fg": ink,
            "fg-muted": muted,
            "bg": page,
            "bg-soft": soft,
            "bg-stripe": soft,
            "bg-quote": soft,
            "border": border,
            "border-soft": border,
            "link": accent,
            "link-hover": primary,
            "mark-bg": mark,
            "kbd-bg": soft,
            "heading-color": heading,
            "heading-rule": accent,
            "quote-rule": accent,
            "table-header-bg": soft,
            "table-header-text": ink,
            "code-bg": soft,
            "code-fg": ink,
        }
    )
    if typography is not None:
        fonts = typography["fonts"]
        text_stack = font_stack(fonts["text"], fonts.get("text_fallback"))
        css_vars["font-family-text"] = text_stack
        css_vars["font-family-headings"] = text_stack
        css_vars["font-family-table"] = text_stack
        css_vars["font-family-code"] = font_stack(
            fonts["code"], fonts.get("code_fallback")
        )
        for role, spec in typography["scales"].items():
            name = "body" if role == "text" else role
            css_vars[f"{name}-size"] = f"{float(spec['size']):g}pt"
            if role != "caption":
                css_vars[f"{name}-weight"] = str(spec["weight"])
    for kind, spec in (callouts or {}).items():
        css_vars[f"callout-{kind}-bg"] = spec["bg"]
        css_vars[f"callout-{kind}-border"] = spec["border"]
    qt_palette = {
        "Window": page,
        "WindowText": ink,
        "Base": page,
        "AlternateBase": soft,
        "Text": ink,
        "PlaceholderText": muted,
        "Button": soft,
        "ButtonText": ink,
        "Highlight": accent,
        "HighlightedText": contrast_text(accent),
        "ToolTipBase": ink,
        "ToolTipText": page,
        "Link": accent,
        "LinkVisited": primary,
    }
    return ThemeVars(css_vars=css_vars, qt_palette=qt_palette)
