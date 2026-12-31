"""What an appearance thumbnail draws, read from the identity owner.

Two independent axes decide how a document looks. The IDENTITY (style)
is a layout: palette, fonts, heading treatment, decorations, table
style. The PAGE FORMAT (composition) is a document profile layered over
a layout: columns, panels, form blocks, margins. epy_docs owns both and
publishes them through its door; this module reads them there, at call
time, and reduces them to plain millimetre geometry that a painter can
draw. It holds no list of identities, no list of formats and no palette:
a thumbnail that disagreed with the document it stands for could only
come from a copy, so there is none.

The display names and the sheet sizes are the owner's too: they are read
from its door (``layout_display_name``, ``document_profile_display_name``,
``page_size_mm``), never copied. The one table kept here
(``thumbnail_columns``) is a drawing choice of the miniature.

Standard library only: this module never imports Qt. The drawing lives
in ``epy_export._ui._thumbnails``.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from functools import cache
from pathlib import Path
from typing import Any

from epy_export._core._loaders import read_setting
from epy_export._core._styles import _door

__all__ = [
    "AXES",
    "CustomTile",
    "IdentityUnavailableError",
    "FORMAT",
    "IDENTITY",
    "AppearanceError",
    "FormBlock",
    "FormatLook",
    "HeadingLook",
    "IdentityLook",
    "PanelShape",
    "Shape",
    "TableLook",
    "format_ids",
    "format_look",
    "identity_ids",
    "identity_look",
    "label",
]

IDENTITY = "identity"
FORMAT = "format"
AXES = (IDENTITY, FORMAT)
LANGUAGES = ("es", "en")
NEUTRAL_LANGUAGE = "en"
"""Language asked of the decorations; their text is drawn as bars."""
HEADING_LEVELS = ("h1", "h2", "h3")
FONT_ROLES = ("heading", "body", "table", "code")
PANEL_KIND = "paragraph"

RGB = tuple[int, int, int]
Point = tuple[float, float]


class AppearanceError(ValueError):
    """An identity, a page format, a language or a declaration is unknown."""


class IdentityUnavailableError(AppearanceError):
    """A published identity whose licensed files are not on this machine."""


@dataclass(frozen=True)
class CustomTile:
    """A user-made identity shown beside the published ones.

    A custom theme is chrome colours plus the epy_docs identity it carries
    (see ``document_layout`` in the theme module), so its tile is that
    identity's miniature with the theme's own colours as chips.

    Attributes:
        tile_id: The id the gallery emits; never one epy_docs publishes.
        label: The text under the miniature.
        identity_id: The published identity the miniature is drawn from, or
            ``""`` for a chrome-only palette, drawn from its chips alone.
        chips: ``#RRGGBB`` colours of the theme, drawn along the foot.
    """

    tile_id: str
    label: str
    identity_id: str
    chips: tuple[str, ...]


@dataclass(frozen=True)
class Shape:
    """One decoration shape in millimetres on the page, bottom first.

    ``kind`` is ``line`` (an open stroke), ``poly`` (a closed shape),
    ``circle`` (``points[0]`` is the centre) or ``text`` (``points[0]`` is
    the anchor and ``fill`` the ink).
    """

    kind: str
    points: tuple[Point, ...]
    fill: RGB | None
    stroke: RGB | None
    stroke_pt: float
    radius_mm: float
    size_pt: float
    width_mm: float


@dataclass(frozen=True)
class HeadingLook:
    """How one heading level is set."""

    level: str
    rgb: RGB
    size_pt: float
    bold: bool
    align: str
    upper: bool
    rule: str
    rule_rgb: RGB
    rule_pt: float


@dataclass(frozen=True)
class TableLook:
    """How a table is ruled and filled."""

    rules: str
    head_style: str
    stripe: bool
    head_fill: RGB
    head_ink: RGB
    stripe_fill: RGB
    rule_rgb: RGB
    rule_outer_pt: float
    rule_head_pt: float
    rule_inner_pt: float


@dataclass(frozen=True)
class IdentityLook:
    """Everything a miniature page of one identity shows."""

    identity_id: str
    page_mm: Point
    margins_mm: tuple[float, float, float, float]
    header_sep_mm: float
    footer_sep_mm: float
    page_rgb: RGB
    ink_rgb: RGB
    muted_rgb: RGB
    accent_rgb: RGB
    code_rgb: RGB
    series: tuple[RGB, ...]
    font_files: Mapping[str, Path]
    body_pt: float
    headings: tuple[HeadingLook, ...]
    numbering: bool
    number_rgb: RGB
    table: TableLook
    header_rule_pt: float
    footer_rule_pt: float
    rule_rgb: RGB
    shapes: tuple[Shape, ...]


@dataclass(frozen=True)
class PanelShape:
    """One comic panel: its place on the sheet grid and its tilted outline."""

    row: int
    x_mm: float
    width_mm: float
    outline: tuple[Point, ...]


@dataclass(frozen=True)
class FormBlock:
    """One block of a form format: what it is and how much room it takes."""

    kind: str
    size_pt: float
    align: str
    space_before_mm: float
    space_after_mm: float
    pt: float
    rows: int
    label_width_mm: float
    fractions: tuple[float, ...]
    height_mm: float
    width_mm: float
    pad_pt: float = 0.0
    columns: int = 1


@dataclass(frozen=True)
class FormatLook:
    """Everything a miniature page of one page format shows.

    ``mode`` is ``columns`` (a plain flow of ``columns`` columns), ``flow``
    (a magazine grid that changes by section), ``panels`` or ``form``.
    ``art`` is the opening and per-page art of a flow format as one
    identity declares it, bottom first, and ``page_rgb`` that identity's
    paper; both are empty when the format is drawn without an identity.
    """

    format_id: str
    mode: str
    page_mm: Point
    margins_mm: tuple[float, float, float, float]
    columns: tuple[tuple[tuple[float, float], ...], ...]
    column_rule_pt: tuple[float, ...]
    opening_mm: float
    side_caption: bool
    panels: tuple[PanelShape, ...]
    panel_rows: int
    row_gap_mm: float
    border_pt: float
    shadow_mm: float
    blocks: tuple[FormBlock, ...]
    cover_variant: str = ""
    contents: bool = False
    two_sided: bool = False
    block_parskip_pt: float = 0.0
    art: tuple[Shape, ...] = ()
    page_rgb: RGB | None = None


def _read(stem: str) -> dict[str, Any]:
    return read_setting(stem)


def identity_ids() -> tuple[str, ...]:
    """Return the identity ids epy_docs publishes, in its order."""
    return tuple(_door.list_layout_ids())


def format_ids() -> tuple[str, ...]:
    """Return the page formats: every document type the writer publishes."""
    return _door.document_types()


def _known(axis: str, item_id: str) -> None:
    """Raise ``AppearanceError`` unless ``item_id`` is published."""
    if axis not in AXES:
        raise AppearanceError(f"unknown axis {axis!r}; axes are {list(AXES)}")
    published = identity_ids() if axis == IDENTITY else format_ids()
    if item_id not in published:
        raise AppearanceError(
            f"unknown {axis} {item_id!r}; epy_docs publishes {list(published)}"
        )


def label(axis: str, item_id: str, language: str) -> str:
    """Return the localized display name of an identity or a page format.

    The names are the owner's: epy_docs publishes them on its door.

    Raises:
        AppearanceError: Naming the axis, id or language that is unknown.
    """
    _known(axis, item_id)
    if language not in LANGUAGES:
        raise AppearanceError(
            f"unknown language {language!r}; languages are {list(LANGUAGES)}"
        )
    if axis == IDENTITY:
        return _door.layout_display_name(item_id, language)
    return _door.document_profile_display_name(item_id, language)


def _margins(style: Mapping[str, Any]) -> tuple[float, float, float, float]:
    """Return ``(top, bottom, left, right)``; the inner margin is the left."""
    m = style["page"]["margins_mm"]
    return (
        float(m["top"]),
        float(m["bottom"]),
        float(m["inner"]),
        float(m["outer"]),
    )


def _shape(item: Any) -> Shape:
    """Reduce one door primitive to a :class:`Shape`."""
    classes = _door.door()
    stroke = getattr(item, "stroke", None)
    pen = None if stroke is None else tuple(stroke.rgb)
    width = 0.0 if stroke is None else float(stroke.width_pt)
    if isinstance(item, classes.Polyline):
        return Shape(
            "line", tuple(item.points), None, pen, width, 0.0, 0.0, 0.0
        )
    if isinstance(item, classes.Polygon):
        return Shape(
            "poly", tuple(item.points), item.fill, pen, width, 0.0, 0.0, 0.0
        )
    if isinstance(item, classes.Circle):
        return Shape(
            "circle",
            (item.center,),
            item.fill,
            pen,
            width,
            float(item.radius_mm),
            0.0,
            0.0,
        )
    if isinstance(item, classes.Text):
        return Shape(
            "text",
            (item.at,),
            item.rgb,
            None,
            0.0,
            0.0,
            float(item.size_pt),
            float(item.width_mm),
        )
    raise AppearanceError(
        f"decoration primitive {type(item).__name__!r} is not drawable"
    )


def _shapes(layout: Mapping[str, Any], page_mm: Point) -> tuple[Shape, ...]:
    """Resolve the page and chapter-opener decorations on the sheet."""
    drawn: list[Shape] = []
    for area in ("page", "chapter_opener"):
        drawn.extend(
            _shape(item)
            for item in _door.resolve_decorations(
                layout, area, page_mm, NEUTRAL_LANGUAGE, 0, None, {}
            )
        )
    return tuple(drawn)


def _heading(layout: Mapping[str, Any], level: str) -> HeadingLook:
    spec = layout["headings"][level]
    scale = layout["type_scale"][level]
    return HeadingLook(
        level,
        _door.role_rgb(layout, spec["color"]),
        float(scale["size_pt"]),
        spec["weight"] == "bold",
        str(spec["align"]),
        scale["case"] == "upper",
        str(spec["rule"]),
        _door.role_rgb(layout, spec["rule_color"]),
        float(spec["rule_pt"]),
    )


def _table(layout: Mapping[str, Any]) -> TableLook:
    spec = layout["tables"]
    pens = spec["rule_pt"]
    role = _door.role_rgb
    return TableLook(
        str(spec["rules"]),
        str(spec["head_style"]),
        bool(spec["stripe"]),
        role(layout, "table_head_fill"),
        role(layout, "table_head_ink"),
        role(layout, "table_stripe"),
        role(layout, "table_rule"),
        float(pens["outer"]),
        float(pens["head"]),
        float(pens["inner"]),
    )


@cache
def identity_look(identity_id: str) -> IdentityLook:
    """Return what the miniature page of ``identity_id`` draws.

    Raises:
        AppearanceError: If epy_docs does not publish the identity.
        IdentityUnavailableError: Naming the font, when a font the identity
            needs is not installed.
    """
    _known(IDENTITY, identity_id)
    layout = _door.load_layout(identity_id)
    try:
        fonts = _door.resolve_fonts(layout)
    except _door.door().AssetError as exc:
        raise IdentityUnavailableError(
            f"identity {identity_id!r}: {exc}"
        ) from exc
    files = {
        role: fonts.roles[role].faces[fonts.roles[role].weight]
        for role in FONT_ROLES
    }
    role = _door.role_rgb
    page_mm = _door.page_size_mm(layout)
    return IdentityLook(
        identity_id,
        page_mm,
        _margins(layout),
        float(layout["page"]["header_sep_mm"]),
        float(layout["page"]["footer_sep_mm"]),
        role(layout, "page"),
        role(layout, "ink"),
        role(layout, "ink_muted"),
        role(layout, "accent"),
        role(layout, "code_fill"),
        tuple(tuple(c) for c in layout["palette"]["series"]),
        files,
        float(layout["type_scale"]["body"]["size_pt"]),
        tuple(_heading(layout, level) for level in HEADING_LEVELS),
        bool(layout["headings"]["numbering"]),
        role(layout, layout["headings"]["number_color"]),
        _table(layout),
        float(layout["header_footer"]["header_rule_pt"]),
        float(layout["header_footer"]["footer_rule_pt"]),
        role(layout, layout["header_footer"]["rule_color"]),
        _shapes(layout, page_mm),
    )


def _form_block(block: Mapping[str, Any]) -> FormBlock:
    """Reduce one declared form block to the room it takes.

    The column fractions of an items block are shares: they are normalised
    by their sum, as the owner's table spec does, and the block carries the
    declared cell padding.
    """
    kind = str(block["kind"])
    size = after = before = pt = height = width = label_w = 0.0
    align = "left"
    rows = 0
    pad = 0.0
    columns = 1
    fractions: tuple[float, ...] = ()
    if kind == "line":
        size, align = float(block["size_pt"]), str(block["align"])
        before = float(block["space_before_mm"])
        after = float(block["space_after_mm"])
    elif kind == "logo":
        height, align = float(block["height_mm"]), str(block["align"])
        after = float(block["space_after_mm"])
    elif kind == "rule":
        pt, after = float(block["pt"]), float(block["space_after_mm"])
    elif kind == "text":
        size, after = float(block["size_pt"]), float(block["space_after_mm"])
    elif kind == "fields":
        columns = int(block["column_count"])
        rows = max(
            sum(
                1
                for row in block["rows"]
                if (int(row["column"]) if columns > 1 else 0) == column
            )
            for column in range(columns)
        )
        label_w = float(block["label_width_mm"])
        size, after = float(block["size_pt"]), float(block["space_after_mm"])
    elif kind in ("items", "accounts"):
        size, after = float(block["size_pt"]), float(block["space_after_mm"])
        shares = tuple(float(c["width_fraction"]) for c in block["columns"])
        fractions = tuple(share / sum(shares) for share in shares)
        pad = float(block["column_pad_pt"])
    elif kind == "totals":
        size, after = float(block["size_pt"]), float(block["space_after_mm"])
        rows = len(block["labels"])
    elif kind == "signature":
        size, before = float(block["size_pt"]), float(block["space_before_mm"])
        height, width = float(block["height_mm"]), float(block["width_mm"])
        rows = len(block["lines"])
    elif kind != "body":
        raise AppearanceError(f"form block kind {kind!r} is not drawable")
    return FormBlock(
        kind,
        size,
        align,
        before,
        after,
        pt,
        rows,
        label_w,
        fractions,
        height,
        width,
        pad,
        columns,
    )


def _empty(
    format_id: str, mode: str, style: Mapping[str, Any]
) -> dict[str, Any]:
    """Return the fields every mode shares, the others at rest."""
    return {
        "format_id": format_id,
        "mode": mode,
        "page_mm": _door.page_size_mm(style),
        "margins_mm": _margins(style),
        "columns": (),
        "column_rule_pt": (),
        "opening_mm": 0.0,
        "side_caption": False,
        "panels": (),
        "panel_rows": 0,
        "row_gap_mm": 0.0,
        "border_pt": 0.0,
        "shadow_mm": 0.0,
        "blocks": (),
    }


def _text_size(style: Mapping[str, Any]) -> Point:
    width, height = _door.page_size_mm(style)
    top, bottom, left, right = _margins(style)
    return (width - left - right, height - top - bottom)


def _flow(format_id: str, style: Mapping[str, Any]) -> FormatLook:
    comp = style["composition"]
    sections = comp["grid"]["sections"]
    size = _text_size(style)
    columns = tuple(
        tuple(
            (rect[0], rect[2]) for rect in _door.column_rects(style, i, size)
        )
        for i in range(len(sections))
    )
    fields = _empty(format_id, "flow", style)
    fields.update(
        columns=columns,
        column_rule_pt=tuple(float(s["rule_pt"]) for s in sections),
        opening_mm=float(comp["opening"]["reserve_mm"]),
        side_caption=comp["caption"] == "side",
    )
    return FormatLook(**fields)


def _panels(format_id: str, style: Mapping[str, Any]) -> FormatLook:
    comp = style["composition"]
    count = sum(len(row) for row in comp["rows"])
    grid = _door.panel_grid(style, [PANEL_KIND] * count, _text_size(style)[0])
    fields = _empty(format_id, "panels", style)
    fields.update(
        panels=tuple(
            PanelShape(
                p.cell.row,
                float(p.x_mm),
                float(p.width_mm),
                tuple(p.look.outline),
            )
            for p in grid
        ),
        panel_rows=max(p.cell.row for p in grid) + 1,
        row_gap_mm=float(comp["row_gap_mm"]),
        border_pt=float(comp["border"]["pt"]),
        shadow_mm=float(comp["border"]["shadow_mm"]),
    )
    return FormatLook(**fields)


def _form(format_id: str, style: Mapping[str, Any]) -> FormatLook:
    fields = _empty(format_id, "form", style)
    comp = style["composition"]
    fields["blocks"] = tuple(_form_block(b) for b in comp["blocks"])
    if "block_parskip_pt" in comp:
        fields["block_parskip_pt"] = float(comp["block_parskip_pt"])
    return FormatLook(**fields)


def _columns(format_id: str, style: Mapping[str, Any]) -> FormatLook:
    count = int(style["page"]["columns"])
    if count not in (1, 2):
        raise AppearanceError(
            f"page format {format_id!r} declares {count} plain columns; "
            "a plain format has one or two"
        )
    gutter = float(_read("thumbnail_columns")["plain_gutter_mm"])
    width = (_text_size(style)[0] - gutter * (count - 1)) / count
    fields = _empty(format_id, "columns", style)
    fields["columns"] = (
        tuple((i * (width + gutter), width) for i in range(count)),
    )
    return FormatLook(**fields)


_COMPOSED = {"flow": _flow, "panels": _panels, "form": _form}


def _flow_art(style: Mapping[str, Any]) -> tuple[Shape, ...]:
    """Resolve the per-page art, then the opening art, of a flow style."""
    page_mm = _door.page_size_mm(style)
    return tuple(
        _shape(item)
        for item in (
            *_door.resolve_folio(style, page_mm, NEUTRAL_LANGUAGE, 0),
            *_door.resolve_opening(style, page_mm, NEUTRAL_LANGUAGE),
        )
    )


@cache
def format_look(format_id: str, identity_id: str | None = None) -> FormatLook:
    """Return what the miniature page of ``format_id`` draws.

    Without ``identity_id`` the composition is carried by whichever
    identity epy_docs lists first and nothing of an identity is drawn: the
    grid, the panels and the form blocks do not depend on it. With an
    identity, a flow format also carries that identity's opening and
    per-page art on its own paper, so the miniature shows the document the
    pair prints.

    Raises:
        AppearanceError: If epy_docs does not publish the format or the
            identity, or declares a composition the thumbnails cannot draw.
    """
    _known(FORMAT, format_id)
    if identity_id is not None:
        _known(IDENTITY, identity_id)
    layout = _door.load_layout(identity_id or identity_ids()[0])
    profile = _door.load_document_profile(format_id)
    style = _door.compose_style(layout, profile)
    traits = {
        "cover_variant": str(profile["cover"]["variant"]),
        "contents": bool(profile["components"]["toc"]),
        # Only a profile that asks for binding draws it; the layout's own
        # two_sided belongs to the identity and is no part of the format.
        "two_sided": "two_sided" in profile["page"]
        and bool(profile["page"]["two_sided"]),
    }
    if "composition" not in style:
        return replace(_columns(format_id, style), **traits)
    mode = style["composition"]["mode"]
    if mode not in _COMPOSED:
        raise AppearanceError(
            f"page format {format_id!r} has composition mode {mode!r}; "
            f"drawable modes are {sorted(_COMPOSED)}"
        )
    look = replace(_COMPOSED[mode](format_id, style), **traits)
    if identity_id is None or mode != "flow":
        return look
    return replace(
        look,
        art=_flow_art(style),
        page_rgb=_door.role_rgb(layout, "page"),
    )
