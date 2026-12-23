"""Type scale and rhythm to CSS (REQ-X8): sizes and spaces in points.

``type_scale`` times the profile's uniform factor gives every size and
space in points; the leading stays a unitless ratio. The rhythm unit
``r`` is the body size times its leading (identity spec 2.2), and the
paragraph spacing and indent follow from it through data, never from a
literal.
"""

from __future__ import annotations

from epy_export._core._styles._css import Declarations, num, var_name
from epy_export._core._styles._reader import StyleReader
from epy_export._core._styles._registry import rhythm

__all__ = ["BODY_ALIGN", "PARAGRAPH", "paragraph_rules", "scale_variables"]

BODY_ALIGN = {"justify": "justify", "left": "left"}
PARAGRAPH = {"space": "space", "indent": "indent"}
NO_LEADING = frozenset({"header_footer"})
"""Type-scale roles that declare a size only: the page margin boxes are
one line. Every other role, the four heading levels included, declares
its own leading."""


def scale_variables(reader: StyleReader, factor: float) -> Declarations:
    """Return a size and, where there is one, a leading variable per role."""
    declarations: list[tuple[str, str]] = []
    for role in reader.children("type_scale"):
        size = reader.number(f"type_scale.{role}.size_pt") * factor
        declarations.append((var_name("size", role), f"{num(size)}pt"))
        if role not in NO_LEADING:
            leading = reader.number(f"type_scale.{role}.leading")
            declarations.append((var_name("leading", role), num(leading)))
    return declarations


def paragraph_rules(
    reader: StyleReader, factor: float
) -> list[tuple[str, Declarations]]:
    """Return the ``(selector, declarations)`` of body paragraphs.

    ``space`` separates paragraphs by half a rhythm unit; ``indent`` indents
    the first line by one em and, as in print, not the paragraph that
    directly follows a heading.
    """
    ratios = rhythm()
    kind = reader.choice("type_scale.body.paragraph", PARAGRAPH)
    unit = (
        reader.number("type_scale.body.size_pt")
        * factor
        * reader.number("type_scale.body.leading")
    )
    if kind == "space":
        gap = num(ratios["paragraph_space_ratio"] * unit)
        return [("p", [("margin", f"0 0 {gap}pt"), ("text-indent", "0")])]
    indent = num(ratios["paragraph_indent_em"])
    return [
        ("p", [("margin", "0"), ("text-indent", f"{indent}em")]),
        ("h1 + p, h2 + p, h3 + p, h4 + p", [("text-indent", "0")]),
    ]
