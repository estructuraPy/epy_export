"""Running header and footer, page breaks and captions as paged-media CSS.

The owner (``epy_docs``) decides what a header, a footer, a page break and
a caption are; this module only writes them as CSS for the browser engine.
Every value is read through the identity door: the slot tokens, the
templates of the folio (``{page}`` and ``{pages}``), the rules, the inks and
the caption position. Nothing is declared here.
"""

from __future__ import annotations

import re
from collections.abc import Mapping, Sequence
from typing import Any

from epy_export._core._styles import _door
from epy_export._core._styles._css import Declarations, num, rule

__all__ = [
    "page_chrome_css",
    "page_chrome_data",
    "page_sheet_mm",
    "page_text_block",
]

#: Slot tokens whose text depends on the page; the others are fixed text.
PAGE_TOKENS = ("page", "page_of_total", "sheet_of_total")
SLOTS = {"left": "left", "center": "center", "right": "right"}
PLACES = ("top", "bottom")
_COUNTERS = {"{page}": "counter(page)", "{pages}": "counter(pages)"}
_SPLIT = re.compile(r"(\{page\}|\{pages\})")


def _css_string(text: str) -> str:
    """Return ``text`` as a quoted CSS string."""
    escaped = text.replace("\\", "\\\\").replace('"', '\\"')
    return '"' + escaped.replace("\n", "\\A ") + '"'


def _content(template: str) -> str:
    """Return the CSS ``content`` of a template with page counters."""
    parts = [part for part in _SPLIT.split(template) if part]
    return " ".join(_COUNTERS.get(part) or _css_string(part) for part in parts)


def _rgb(colour: Sequence[int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*colour)


def _template(spec: Any, token: str, language: str) -> str | None:
    """Return the template of a page-dependent slot, or ``None`` if empty."""
    if token == "":
        return None
    if token == "page":
        return str(spec.folio_format)
    return _door.label(token, language)


def _boxes(
    style: Mapping[str, Any],
    spec: Any,
    place: str,
    fields: Mapping[str, str],
    language: str,
) -> list[tuple[str, Declarations]]:
    tokens = spec.header if place == "top" else spec.footer
    rule_mm = spec.header_rule_mm if place == "top" else spec.footer_rule_mm
    edge = "bottom" if place == "top" else "top"
    boxes: list[tuple[str, Declarations]] = []
    for slot, token in zip(SLOTS, tokens, strict=True):
        if token in PAGE_TOKENS or token == "":
            template = _template(spec, token, language)
        else:
            template = _door.header_footer_text(
                style, token, fields, language, 1, 1
            )
        if template is None and not rule_mm:
            continue
        declarations: list[tuple[str, str]] = [
            ("content", _content(template) if template else '""'),
            ("font-size", f"{num(spec.font_pt)}pt"),
            ("color", _rgb(spec.ink)),
        ]
        if rule_mm:
            declarations.append(
                (
                    f"border-{edge}",
                    f"{num(rule_mm)}mm solid {_rgb(spec.rule_color)}",
                )
            )
        boxes.append((f"@{place}-{slot}", declarations))
    return boxes


def _page_rules(
    style: Mapping[str, Any], fields: Mapping[str, str], language: str
) -> list[str]:
    spec = _door.header_footer_spec(style)
    blocks: list[str] = [*_sheet_rules(style)]
    inner = ""
    for place in PLACES:
        for selector, declarations in _boxes(
            style, spec, place, fields, language
        ):
            inner += "  " + rule(selector, declarations).replace(
                "\n", "\n  "
            ) + "\n"
    blocks.append("@page {\n" + inner + "}")
    if spec.first_page == "none":
        silent = "".join(
            f"  @{place}-{slot} {{ content: none; border: none; }}\n"
            for place in PLACES
            for slot in SLOTS
        )
        blocks.append("@page :first {\n" + silent + "}")
    return blocks


def _sheet_rules(style: Mapping[str, Any]) -> list[str]:
    """Return the sheet size and margins the owner declares as ``@page``."""
    pagination = _door.pagination_spec(style)
    width, height = pagination.sheet_mm
    top, bottom, inner, outer = pagination.margins_mm

    def margin(left: float, right: float) -> str:
        return " ".join(
            f"{num(value)}mm" for value in (top, right, bottom, left)
        )

    size = f"{num(width)}mm {num(height)}mm"
    # A picture is never taller than the text block, less room for its
    # caption; its proportions are kept.
    pictures = rule(
        "img",
        [
            ("max-height", f"calc({num(height - top - bottom)}mm - 4em)"),
            ("object-fit", "contain"),
        ],
    )
    if not pagination.two_sided:
        return [
            pictures,
            "@page {\n"
            f"  size: {size};\n  margin: {margin(inner, outer)};\n"
            "}"
        ]
    return [
        pictures,
        f"@page {{ size: {size}; }}",
        f"@page :right {{ margin: {margin(inner, outer)}; }}",
        f"@page :left {{ margin: {margin(outer, inner)}; }}",
    ]


def _break_rules(style: Mapping[str, Any]) -> list[str]:
    pagination = _door.pagination_spec(style)
    rules = [
        rule(level, [("break-before", "page")])
        for level in pagination.new_page_before
    ]
    if pagination.keep_callouts_whole:
        rules.append(rule(".callout", [("break-inside", "avoid")]))
    if pagination.heading_keep_mm is not None:
        rules.append(
            rule(
                "h1, h2, h3, h4",
                [
                    ("break-after", "avoid"),
                    ("orphans", "2"),
                ],
            )
        )
    return rules


def _caption_rules(style: Mapping[str, Any], language: str) -> list[str]:
    rules: list[str] = []
    selectors = {"figure": "figcaption", "table": "table > caption"}
    for kind, selector in selectors.items():
        spec = _door.caption_spec(style, kind, language)
        side = "top" if spec.position == "top" else "bottom"
        rules.append(
            rule(
                selector,
                [
                    ("caption-side", side),
                    ("font-size", f"{num(spec.font_pt)}pt"),
                    ("text-align", spec.align),
                ],
            )
        )
    return rules


def page_chrome_css(
    identity_id: str,
    format_id: str,
    *,
    language: str,
    fields: Mapping[str, str],
) -> str:
    """Return the running header, footer, page breaks and captions as CSS.

    Args:
        identity_id: A layout id the owner publishes.
        format_id: A document profile id the owner publishes.
        language: ``es`` or ``en``, the language of the fixed words.
        fields: The values of the slot tokens that are project data
            (for example ``project_code``); a token without a value is
            refused by the owner.

    Returns:
        ``@page`` margin boxes, break rules and caption rules.
    """
    layout = _door.load_layout(identity_id)
    style = _door.compose_style(layout, _door.load_document_profile(format_id))
    blocks = [
        *_page_rules(style, fields, language),
        *_break_rules(style),
        *_caption_rules(style, language),
    ]
    return "\n".join(blocks) + "\n"


def page_sheet_mm(identity_id: str, format_id: str) -> tuple[float, float]:
    """Return the sheet ``(width, height)`` in millimetres the owner declares.

    Args:
        identity_id: A layout id the owner publishes.
        format_id: A document profile id the owner publishes.

    Returns:
        The page the printed document is laid out on, the one
        :func:`page_chrome_css` writes as ``@page { size }``.
    """
    layout = _door.load_layout(identity_id)
    style = _door.compose_style(layout, _door.load_document_profile(format_id))
    width, height = _door.pagination_spec(style).sheet_mm
    return (float(width), float(height))


def page_text_block(
    identity_id: str, format_id: str
) -> tuple[float, float, float]:
    """Return the room a line of body text has and the size it is set in.

    Args:
        identity_id: A layout id the owner publishes.
        format_id: A document profile id the owner publishes.

    Returns:
        ``(width_mm, body_font_pt, min_font_pt)``: the sheet less its side
        margins (one column of it where the body flows in columns), the
        size of the body text, and the smallest legible size the layout
        allows a scaled element.
    """
    layout = _door.load_layout(identity_id)
    style = _door.compose_style(layout, _door.load_document_profile(format_id))
    pagination = _door.pagination_spec(style)
    _top, _bottom, inner, outer = pagination.margins_mm
    width = float(pagination.sheet_mm[0]) - float(inner) - float(outer)
    composition = style.get("composition")
    if composition is not None and composition["mode"] == "flow":
        first = composition["grid"]["sections"][0]
        columns = int(first["columns"])
        width = (width - float(first["gutter_mm"]) * (columns - 1)) / columns
    return (
        width,
        float(style["type_scale"]["body"]["size_pt"]),
        float(_door.header_footer_spec(style).min_size_pt),
    )


def _slot_templates(
    style: Mapping[str, Any],
    spec: Any,
    tokens: Sequence[str],
    fields: Mapping[str, str],
    language: str,
) -> dict[str, str]:
    """Return the text of each slot, ``{page}`` and ``{pages}`` unresolved."""
    texts: dict[str, str] = {}
    for slot, token in zip(SLOTS, tokens, strict=True):
        if token in PAGE_TOKENS or token == "":
            text = _template(spec, token, language) or ""
        else:
            text = _door.header_footer_text(
                style, token, fields, language, 1, 1
            )
        texts[slot] = text
    return texts


def page_chrome_data(
    identity_id: str,
    format_id: str,
    *,
    language: str,
    fields: Mapping[str, str],
) -> dict[str, Any]:
    """Return the identity's page chrome as engine-neutral data.

    One identity, several engines: this is the data every engine renders in
    its own medium (Paged.js writes it as ``@page`` boxes, a slide deck as
    its print page, a LaTeX class as its running head). Nothing here is
    CSS.

    Args:
        identity_id: A layout id the owner publishes.
        format_id: A document profile id the owner publishes.
        language: ``es`` or ``en``, the language of the fixed words.
        fields: The values of the slot tokens that are project data.

    Returns:
        A mapping with ``sheet_mm``, ``margins_mm`` (top, bottom, inner,
        outer), ``two_sided``, ``first_page`` (``none`` keeps page one
        silent), ``header`` and ``footer`` (slot -> text with ``{page}`` and
        ``{pages}`` placeholders), ``header_rule_mm``, ``footer_rule_mm``,
        ``rule_rgb``, ``ink_rgb``, ``font_pt`` and ``min_font_pt`` (the
        smallest legible size the layout allows a scaled text).
    """
    layout = _door.load_layout(identity_id)
    style = _door.compose_style(layout, _door.load_document_profile(format_id))
    spec = _door.header_footer_spec(style)
    pagination = _door.pagination_spec(style)
    return {
        "sheet_mm": tuple(float(v) for v in pagination.sheet_mm),
        "margins_mm": tuple(float(v) for v in pagination.margins_mm),
        "two_sided": bool(pagination.two_sided),
        "first_page": spec.first_page,
        "header": _slot_templates(style, spec, spec.header, fields, language),
        "footer": _slot_templates(style, spec, spec.footer, fields, language),
        "header_rule_mm": float(spec.header_rule_mm),
        "footer_rule_mm": float(spec.footer_rule_mm),
        "rule_rgb": tuple(int(v) for v in spec.rule_color),
        "ink_rgb": tuple(int(v) for v in spec.ink),
        "font_pt": float(spec.font_pt),
        "min_font_pt": float(spec.min_size_pt),
    }

