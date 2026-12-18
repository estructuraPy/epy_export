"""Tables and callouts to CSS (REQ-X13, REQ-X15), read from the layout.

A table is ruled, headed, striped and padded as its identity declares,
and a callout is a box, a bar or a bare label in the kind's own colour.
Every colour is a palette variable (or, for a callout kind, the colour
the layout names for it); every ratio comes from the rhythm data. A value
the translation does not know is refused by its key path.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from epy_export._core._style._css import Declarations, num
from epy_export._core._style._door import (
    callout_look,
    layout_error,
    table_spec,
)
from epy_export._core._style._headings import WEIGHT
from epy_export._core._style._reader import StyleReader
from epy_export._core._style._registry import rhythm

__all__ = ["callout_rules", "hex_colour", "table_rules"]

PT_PER_MM = 72 / 25.4
"""Points in a millimetre: the owner resolves rules and padding in mm."""
TABLE_RULES = {
    "booktabs": "booktabs",
    "horizontal": "horizontal",
    "grid": "grid",
}
HEAD_STYLES = {"fill": "fill", "rule": "rule"}
PEN_NAMES = ("top", "head", "inner", "bottom")
CALLOUT_STYLES = {"box": "box", "bar": "bar", "label": "label"}
TITLE_CASE = {"none": "none", "upper": "uppercase"}


def hex_colour(rgb: object) -> str:
    """Return ``#RRGGBB`` for a three-number colour, refusing anything else."""
    if (
        not isinstance(rgb, (list, tuple))
        or len(rgb) != 3
        or not all(isinstance(c, int) and 0 <= c <= 255 for c in rgb)
    ):
        raise layout_error(
            f"colour: expected [r, g, b] in 0..255, got {rgb!r}"
        )
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _declared_pen(reader: StyleReader, name: str) -> str:
    """Return the CSS border of one pen of ``tables.ruling.pens``."""
    path = f"tables.ruling.pens.{name}"
    spec = reader.get(path)
    if spec == "none":
        return "none"
    if not isinstance(spec, Mapping):
        raise layout_error(
            f"layout {reader.layout_id!r}: {path}: expected 'none' or a "
            f"pen, got {spec!r}"
        )
    pt = reader.number(f"{path}.pt")
    second = reader.number(f"{path}.second_pt")
    colour = reader.role_at(f"{path}.color")
    if second:
        return f"{num(pt + 2 * second)}pt double {colour}"
    return f"{num(pt)}pt solid {colour}"


def _plain_pens(reader: StyleReader, spec: Any) -> dict[str, str]:
    """Return the plain pens of a resolved table style, in the rule colour."""
    ink = reader.palette_var("table_rule")
    outer = f"{num(spec.outer_rule_mm * PT_PER_MM)}pt solid {ink}"
    inner = f"{num(spec.inner_rule_mm * PT_PER_MM)}pt solid {ink}"
    head = spec.head_rule_mm * PT_PER_MM
    return {
        "top": outer,
        "bottom": outer,
        "inner": inner,
        "head": f"{num(head)}pt solid {ink}" if head else inner,
    }


def _pens(reader: StyleReader, spec: Any) -> dict[str, str]:
    """Return the top/head/inner/bottom pens of the table style.

    The resolved ``rule_pt`` always gives the plain pens in the table-rule
    colour; an identity that declares ``ruling`` names every pen and so
    replaces them.
    """
    if not spec.hand_ruled:
        return _plain_pens(reader, spec)
    return {name: _declared_pen(reader, name) for name in PEN_NAMES}


_T = TypeVar("_T")


def _allowed(
    reader: StyleReader, path: str, value: str, allowed: Mapping[str, _T]
) -> _T:
    """Return ``allowed[value]``, or refuse ``value`` naming its key path."""
    if value not in allowed:
        raise layout_error(
            f"layout {reader.layout_id!r}: {path}: {value!r} is not one "
            f"of {sorted(allowed)}"
        )
    return allowed[value]


def table_rules(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Return the ``(selector, declarations)`` of the table treatment.

    The treatment is the owner's resolved ``table_spec`` (read through the
    recording view, so the leaves it reads count as consumed); the face is
    the ``table`` role's own (``ROLE_SELECTORS`` in the stylesheet), so a
    handwritten identity sets its tables in its table font.
    """
    spec = table_spec(reader.recorded())
    mode = _allowed(reader, "tables.rules", spec.rules, TABLE_RULES)
    head_style = _allowed(
        reader, "tables.head_style", spec.head_style, HEAD_STYLES
    )
    weight = _allowed(reader, "tables.head_weight", spec.head_weight, WEIGHT)
    pad_x = spec.cell_pad_x_mm * PT_PER_MM
    pad_y = spec.cell_pad_y_mm * PT_PER_MM
    pens = _pens(reader, spec)
    rules: list[tuple[str, Declarations]] = [
        ("table, th, td", [("color", reader.palette_var("table_ink"))]),
        (
            "table",
            [
                ("border-collapse", "collapse"),
                ("border-top", pens["top"]),
                ("border-bottom", pens["bottom"]),
            ],
        ),
        ("th, td", [("padding", f"{num(pad_y)}pt {num(pad_x)}pt")]),
    ]
    if mode == "grid":
        rules.append(("th, td", [("border", pens["inner"])]))
    else:
        rules.append(("tbody tr + tr td", [("border-top", pens["inner"])]))
    head = [("font-weight", str(weight)), ("border-bottom", pens["head"])]
    if head_style == "fill":
        head += [
            ("background", reader.palette_var("table_head_fill")),
            ("color", reader.palette_var("table_head_ink")),
        ]
    rules.append(("thead th", head))
    if spec.stripe_fill is not None:
        rules.append(
            (
                "tbody tr:nth-child(even) td",
                [("background", reader.palette_var("table_stripe"))],
            )
        )
    return rules


def _callout_body(
    style: str, colour: str, alpha: float, bar_pt: float, box_pt: str
) -> Declarations:
    """Return the box, the bar or nothing, in the colour of one kind."""
    fill = (
        "background",
        f"color-mix(in srgb, {colour} {num(alpha * 100)}%, transparent)",
    )
    if style == "box":
        return [("border", f"{box_pt} solid {colour}"), fill]
    if style == "bar":
        return [
            ("border", "none"),
            ("border-left", f"{num(bar_pt)}pt solid {colour}"),
            fill,
        ]
    return [("border", "none"), ("background", "none")]


def callout_rules(reader: StyleReader) -> list[tuple[str, Declarations]]:
    """Return the ``(selector, declarations)`` of every callout kind.

    Each kind is the owner's language-free ``callout_look`` (read through
    the recording view). The fill opacity is the one leaf it blends away,
    so the layout's own ``callouts.fill_alpha`` is read beside it.
    """
    view = reader.recorded()
    alpha = reader.number("callouts.fill_alpha")
    kinds = reader.children("callouts.colors")
    for kind in kinds:  # a malformed colour is refused before it is resolved
        hex_colour(reader.get(f"callouts.colors.{kind}"))
    looks = {kind: callout_look(view, kind) for kind in kinds}
    first = looks[kinds[0]]
    style = _allowed(reader, "callouts.style", first.style, CALLOUT_STYLES)
    weight = _allowed(
        reader, "callouts.title_weight", first.title_weight, WEIGHT
    )
    case = _allowed(
        reader, "callouts.title_case", first.title_case, TITLE_CASE
    )
    ratios = rhythm()

    def token(name: str) -> float:
        """Return the layout's own ratio, else the engine's rhythm one."""
        declared = getattr(first, name)
        return ratios[f"callout_{name}"] if declared is None else declared

    box_pt = f"{num(token('box_border_em'))}em"
    base: list[tuple[str, str]] = [
        (
            "padding",
            f"{num(token('pad_y_em'))}em {num(token('pad_x_em'))}em",
        ),
        ("margin", f"{num(token('gap_em'))}em 0"),
        ("border-radius", f"{num(first.radius_mm * PT_PER_MM)}pt"),
    ]
    if first.keep_whole:
        base.append(("break-inside", "avoid"))
    rules: list[tuple[str, Declarations]] = [(".callout", base)]
    for kind, look in looks.items():
        colour = hex_colour(list(look.color))
        rules.append(
            (
                f".callout-{kind}",
                _callout_body(
                    style, colour, alpha, look.bar_mm * PT_PER_MM, box_pt
                ),
            )
        )
        rules.append(
            (
                f".callout-{kind} .callout-title",
                [
                    ("color", colour),
                    ("font-weight", str(weight)),
                    ("text-transform", case),
                ],
            )
        )
    return rules
