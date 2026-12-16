"""A live miniature page that restyles as a theme is edited.

It shows a heading, a paragraph, a callout and a code block painted from the
colours and, when the typography and callout sections are on, from their
values. Pure Qt rich text: no web view, so it is cheap and testable.
"""

from __future__ import annotations

from html import escape
from typing import Any

from PySide6.QtWidgets import QTextBrowser, QWidget

__all__ = ["ThemePreview", "preview_html"]

_SAMPLES = {
    "en": {
        "heading": "Heading",
        "body": "Body text shows the text colour and the type scale.",
        "callout": "A callout restyles with the callout colours.",
        "code": "value = compute(1 + 2)",
    },
    "es": {
        "heading": "Título",
        "body": "El texto de cuerpo muestra el color y la escala tipográfica.",
        "callout": "Un aviso se restiliza con los colores de los avisos.",
        "code": "valor = calcular(1 + 2)",
    },
}


def preview_html(
    language: str,
    colors: dict[str, str],
    typography: dict[str, Any] | None,
    callouts: dict[str, dict[str, str]] | None,
) -> str:
    """Return the sample page as HTML for the given theme values.

    Args:
        language: ``"es"`` or ``"en"``.
        colors: The eight palette colours.
        typography: The typography block, or ``None`` for the palette alone.
        callouts: The callouts block, or ``None`` for the palette alone.

    Raises:
        ValueError: On a language other than ``es`` or ``en``.
    """
    if language not in _SAMPLES:
        raise ValueError(
            f"unknown language {language!r}; languages are {list(_SAMPLES)}"
        )
    sample = _SAMPLES[language]
    body_font = ""
    code_font = "monospace"
    body_pt = 11.0
    heading_pt = 20.0
    heading_color = colors["primary"]
    if typography is not None:
        body_font = f"font-family: '{escape(typography['fonts']['text'])}';"
        code_font = f"'{escape(typography['fonts']['code'])}'"
        body_pt = typography["scales"]["text"]["size"]
        heading_pt = typography["scales"]["h1"]["size"]
        heading_color = typography["heading_color"]
    callout_bg = colors["surface_alt"]
    callout_border = colors["accent"]
    if callouts is not None:
        callout_bg = callouts["note"]["bg"]
        callout_border = callouts["note"]["border"]
    return (
        f"<body style=\"background:{colors['surface']};"
        f"color:{colors['text']};{body_font}font-size:{body_pt}pt;\">"
        f"<h1 style=\"color:{heading_color};font-size:{heading_pt}pt;\">"
        f"{escape(sample['heading'])}</h1>"
        f"<p>{escape(sample['body'])}</p>"
        f"<table width=\"100%\" cellpadding=\"6\"><tr>"
        f"<td style=\"background:{callout_bg};"
        f"border-left:4px solid {callout_border};\">"
        f"{escape(sample['callout'])}</td></tr></table>"
        f"<pre style=\"background:{colors['surface_alt']};"
        f"color:{colors['text']};font-family:{code_font};\">"
        f"{escape(sample['code'])}</pre></body>"
    )


class ThemePreview(QTextBrowser):
    """The live preview pane of the theme editor."""

    def __init__(self, language: str, parent: QWidget | None = None) -> None:
        """Build an empty pane for ``language``."""
        super().__init__(parent)
        self._language = language
        self.setMinimumHeight(170)

    def show_theme(
        self,
        colors: dict[str, str],
        typography: dict[str, Any] | None,
        callouts: dict[str, dict[str, str]] | None,
    ) -> None:
        """Restyle the sample page with the given theme values."""
        self.setHtml(
            preview_html(self._language, colors, typography, callouts)
        )
