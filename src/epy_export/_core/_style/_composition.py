"""A page format as CSS: margins and the composition of the body.

The composed style of an identity and a document profile carries the page
margins and, for a composed format, how the body is laid out: columns with
a drop cap and a pull quote (``flow``), bordered panels with narration
(``panels``) or the plain block flow of a form (``form``). Colours are
palette variables and the heading face is the identity's own; an unknown
composition mode is refused by its key path.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence

from epy_export._core._style._css import Declarations, num
from epy_export._core._style._door import layout_error
from epy_export._core._style._reader import StyleReader
from epy_export._core._style._registry import rhythm

__all__ = ["composition_rules"]

MODES = {"flow": "flow", "panels": "panels", "form": "form"}
HEADING_FACE = "var(--epy-font-heading)"
SECTION_KEYS = ("columns", "gutter_mm", "rule_pt")
FORM_BLOCK_CLASS = "epy-form-block"


def _margins(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Return the ``@page`` margin of the format (outer is the right edge)."""
    sides = [
        num(reader.number(f"page.margins_mm.{side}"))
        for side in ("top", "outer", "bottom", "inner")
    ]
    return [("@page", [("margin", " ".join(f"{side}mm" for side in sides))])]


def _first_section(reader: StyleReader) -> Mapping[str, float]:
    """Return the first section of the grid: the body's own columns."""
    path = "composition.grid.sections"
    sections = reader.get(path)
    if (
        not isinstance(sections, Sequence)
        or not sections
        or not isinstance(sections[0], Mapping)
    ):
        raise layout_error(
            f"layout {reader.layout_id!r}: {path}: expected a list of "
            "sections, got none"
        )
    for key in SECTION_KEYS:
        if key not in sections[0]:
            raise layout_error(
                f"layout {reader.layout_id!r}: {path}.0.{key}: required "
                "key is missing"
            )
    return sections[0]


def _flow(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Columns from the first section, drop cap and pull quote."""
    section = _first_section(reader)
    columns = int(section["columns"])
    gutter = float(section["gutter_mm"])
    rule = float(section["rule_pt"])
    rule_colour = reader.role_at("composition.grid.rule_color")
    lines = reader.number("composition.drop_cap.lines")
    ratios = rhythm()
    quote = "composition.pull_quote"
    return [
        (
            "body",
            [
                ("column-count", str(columns)),
                ("column-gap", f"{num(gutter)}mm"),
                ("column-rule", f"{num(rule)}pt solid {rule_colour}"),
            ],
        ),
        ("h1, h2", [("column-span", "all")]),
        (
            "h2 + p::first-letter",
            [
                ("float", "left"),
                ("font-size", f"{num(lines * ratios['drop_cap_line_em'])}em"),
                (
                    "line-height",
                    num(ratios["drop_cap_line_height_ratio"]),
                ),
                ("color", reader.role_at("composition.drop_cap.color")),
                ("font-family", HEADING_FACE),
                (
                    "padding-right",
                    f"{num(reader.number('composition.drop_cap.gap_mm'))}mm",
                ),
            ],
        ),
        (
            "blockquote",
            [
                ("font-family", HEADING_FACE),
                ("font-size", f"{num(reader.number(f'{quote}.size_pt'))}pt"),
                ("line-height", num(reader.number(f"{quote}.leading"))),
                ("color", reader.role_at(f"{quote}.color")),
                (
                    "border-top",
                    f"{num(reader.number(f'{quote}.rule_pt'))}pt solid "
                    f"{reader.role_at(f'{quote}.rule_color')}",
                ),
                (
                    "margin-left",
                    f"{num(reader.number(f'{quote}.indent_mm'))}mm",
                ),
            ],
        ),
    ]


def _panels(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Bordered, shadowed panels and the narration box."""
    border = "composition.border"
    narration = "composition.narration"
    ink = reader.role_at(f"{border}.color")
    shadow = num(reader.number(f"{border}.shadow_mm"))
    narration_ink = reader.role_at(f"{narration}.ink")
    return [
        (
            "p, figure, pre",
            [
                (
                    "border",
                    f"{num(reader.number(f'{border}.pt'))}pt solid {ink}",
                ),
                ("background", reader.role_at(f"{border}.fill")),
                (
                    "padding",
                    f"{num(reader.number(f'{border}.inset_mm'))}mm",
                ),
                ("box-shadow", f"{shadow}mm {shadow}mm 0 {ink}"),
                (
                    "margin-bottom",
                    f"{num(reader.number('composition.row_gap_mm'))}mm",
                ),
            ],
        ),
        (
            "blockquote",
            [
                ("background", reader.role_at(f"{narration}.fill")),
                ("color", narration_ink),
                (
                    "border",
                    f"{num(reader.number(f'{narration}.rule_pt'))}pt solid "
                    f"{narration_ink}",
                ),
                (
                    "padding",
                    f"{num(reader.number(f'{narration}.pad_mm'))}mm",
                ),
                (
                    "font-size",
                    f"{num(reader.number(f'{narration}.size_pt'))}pt",
                ),
            ],
        ),
    ]


def _form(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """A form is the plain block flow: its margins and its paragraph gap.

    A form that declares ``block_parskip_pt`` sets the gap between
    paragraphs INSIDE its blocks only (the owner's ``form_blocks_latex``
    opens that gap in the head group and in the closing box), so the form's
    height does not depend on the identity's spacing there. The body's own
    paragraphs keep the identity's gap: the rule is scoped to the
    paragraphs of an element of class ``FORM_BLOCK_CLASS``, the mark of a
    non-body block of the form, never to every ``p``.
    """
    if reader.maybe("composition.block_parskip_pt") is None:
        return []
    gap = num(reader.number("composition.block_parskip_pt"))
    return [(f".{FORM_BLOCK_CLASS} p", [("margin-block", f"0 {gap}pt")])]


_COMPOSED = {"flow": _flow, "panels": _panels, "form": _form}


def composition_rules(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Return the ``(selector, declarations)`` of one composed page format.

    ``reader`` reads the composed style of an identity and a profile. A
    profile without a ``composition`` (paper, book, notebook, slides) sets
    its margins only.
    """
    rules = _margins(reader)
    if reader.maybe("composition") is None:
        return rules
    mode = reader.choice("composition.mode", MODES)
    return [*rules, *_COMPOSED[mode](reader)]
