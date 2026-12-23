"""Heading roles to CSS (REQ-X9): colour, weight, case, rule and numbering.

Every heading level takes its colour from a palette role, never from an
ordinal. A small-caps case is refused when the heading's own font file does
not carry the OpenType ``smcp`` feature, because the browser would
otherwise synthesise capitals scaled down and the print engine would not.
A run-in heading is inline, so the vertical space before it is the
paragraph space of the text above: CSS gives an inline box no top margin.
"""

from __future__ import annotations

from typing import Any

from epy_export._core._styles._css import Declarations, num
from epy_export._core._styles._door import layout_error
from epy_export._core._styles._fonts import font_has_feature
from epy_export._core._styles._reader import StyleReader
from epy_export._core._styles._registry import rhythm

__all__ = ["HEADING_LEVELS", "heading_rules"]

HEADING_LEVELS = ("h1", "h2", "h3", "h4")
WEIGHT = {"regular": 400, "bold": 700}
SLANT = {"normal": "normal", "italic": "italic"}
ALIGN = {"left": "left", "center": "center"}
RULE = {name: name for name in ("none", "below", "above", "double_below")}
SMALL_CAPS = (("text-transform", "none"), ("font-variant-caps", "small-caps"))
CASE = {
    "none": (("text-transform", "none"), ("font-variant-caps", "normal")),
    "upper": (
        ("text-transform", "uppercase"),
        ("font-variant-caps", "normal"),
    ),
    "small_caps": SMALL_CAPS,
}
_FACE = {
    (400, "normal"): "regular",
    (700, "normal"): "bold",
    (400, "italic"): "italic",
    (700, "italic"): "bold_italic",
}


def _rule_declarations(
    kind: str, width_pt: float, colour: str
) -> Declarations:
    if kind == "none":
        return []
    if kind == "above":
        return [("border-top", f"{num(width_pt)}pt solid {colour}")]
    if kind == "below":
        return [("border-bottom", f"{num(width_pt)}pt solid {colour}")]
    # CSS "double" splits its width into two strokes and a gap of equal
    # size, so three times the stroke gives two strokes of ``width_pt``.
    return [("border-bottom", f"{num(3 * width_pt)}pt double {colour}")]


def _require_small_caps(
    reader: StyleReader, fonts: Any, level: str, weight: int, slant: str
) -> None:
    font = fonts.roles["heading"]
    style = _FACE[(weight, slant)]
    if not font_has_feature(font.faces[style], "smcp"):
        raise layout_error(
            f"layout {reader.layout_id!r}: type_scale.{level}.case: "
            f"'small_caps' needs the OpenType feature smcp, which the "
            f"{style!r} file of font {font.asset_id!r} does not carry"
        )


def _level_rules(
    reader: StyleReader, level: str, factor: float, fonts: Any, gap: str
) -> list[tuple[str, Declarations]]:
    head = f"headings.{level}"
    scale = f"type_scale.{level}"
    weight = reader.choice(f"{head}.weight", WEIGHT)
    slant = reader.choice(f"{head}.style", SLANT)
    case = reader.choice(f"{scale}.case", CASE)
    if case == SMALL_CAPS:
        _require_small_caps(reader, fonts, level, weight, slant)
    kind = reader.choice(f"{head}.rule", RULE)
    width = reader.number(f"{head}.rule_pt")
    colour = reader.role_at(f"{head}.rule_color")
    before = reader.number(f"{scale}.space_before_pt") * factor
    after = reader.number(f"{scale}.space_after_pt") * factor
    declarations: list[tuple[str, str]] = [
        ("font-size", f"var(--epy-size-{level})"),
        ("line-height", f"var(--epy-leading-{level})"),
        ("color", reader.role_at(f"{head}.color")),
        ("font-weight", str(weight)),
        ("font-style", slant),
        ("text-align", reader.choice(f"{head}.align", ALIGN)),
        *case,
        (
            "break-before",
            "page" if reader.get(f"{scale}.new_page") else "auto",
        ),
    ]
    run_in = bool(reader.get(f"{head}.run_in"))
    if run_in:
        declarations += [("display", "inline"), ("margin", f"0 {gap} 0 0")]
    else:
        declarations.append(("margin", f"{num(before)}pt 0 {num(after)}pt"))
    declarations += _rule_declarations(kind, width, colour)
    rules: list[tuple[str, Declarations]] = [(level, declarations)]
    if run_in:
        rules.append(
            (f"{level} + p", [("display", "inline"), ("text-indent", "0")])
        )
    return rules


def _numbering_rules(colour: str, gap: str) -> list[tuple[str, Declarations]]:
    rules: list[tuple[str, Declarations]] = [
        ("body", [("counter-reset", "epy-h1")])
    ]
    counters: list[str] = []
    for index, level in enumerate(HEADING_LEVELS):
        counters.append(f"counter(epy-{level})")
        below = HEADING_LEVELS[index + 1 :][:1]
        rules.append(
            (
                level,
                [
                    ("counter-increment", f"epy-{level}"),
                    *[("counter-reset", f"epy-{name}") for name in below],
                ],
            )
        )
        rules.append(
            (
                f"{level}::before",
                [
                    ("content", ' "." '.join(counters)),
                    ("color", colour),
                    ("margin-inline-end", gap),
                ],
            )
        )
    rules.append(
        (
            ", ".join(f"{level}.unnumbered" for level in HEADING_LEVELS),
            [("counter-increment", "none")],
        )
    )
    rules.append(
        (
            ", ".join(
                f"{level}.unnumbered::before" for level in HEADING_LEVELS
            ),
            [("content", "none")],
        )
    )
    return rules


def heading_rules(
    reader: StyleReader, factor: float, fonts: Any
) -> list[tuple[str, Declarations]]:
    """Return the ``(selector, declarations)`` of every heading rule."""
    gap = f"{num(rhythm()['heading_gap_em'])}em"
    numbering = reader.get("headings.numbering")
    number_colour = reader.role_at("headings.number_color")
    rules: list[tuple[str, Declarations]] = [
        (
            ", ".join(HEADING_LEVELS),
            [
                ("font-family", "var(--epy-font-heading)"),
                ("font-weight", "var(--epy-weight-heading)"),
                ("font-variant-numeric", "var(--epy-numeric-heading, normal)"),
                ("break-after", "avoid"),
                ("break-inside", "avoid"),
            ],
        )
    ]
    for level in HEADING_LEVELS:
        rules += _level_rules(reader, level, factor, fonts, gap)
    if numbering:
        rules += _numbering_rules(number_colour, gap)
    return rules
