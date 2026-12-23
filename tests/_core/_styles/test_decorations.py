"""Decorations drawn as HTML and SVG: what epy_docs resolves, no more."""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._styles import _decorations as drawer
from epy_export._core._styles import (
    draw_decoration,
    fitted_canvas,
    resolve_style_fonts,
    section_break_canvas,
)
from epy_export._core._styles._door import (
    door,
    resolve_decorations,
)
from epy_export._core._styles._registry import Undrawn

from ._support import LAYOUT_IDS, edited

LETTER = (215.9, 279.4)
TEXT_WIDTH = 150.0
FIELDS = {
    "title": "Memoria de calculo",
    "short_title": "Memoria",
    "author": "A. Autor",
    "date": "2026-12-14",
    "version": "1.0",
    "chapter_number": "3",
    "page": "7",
    "offer_number": "OF-2026-1",
    "client": "Cliente S.A.",
    "valid_until": "2027-01-14",
    "total_amount": "CRC 1 000 000",
}
SHEET_AREAS = ("cover", "chapter_opener", "page")
DECORATED = ("classic", "creative", "handwritten")
LINE = {
    "kind": "line",
    "origin": "top_left",
    "x1": 10,
    "y1": 20,
    "x2": 110,
    "y2": 20,
    "stroke": {"color": "accent", "pt": 2, "dash_mm": [3, 1]},
    "wobble": "none",
    "repeat": "none",
}
RECT = {
    "kind": "rect",
    "origin": "top_left",
    "x": 10,
    "y": 30,
    "w": 20,
    "h": 10,
    "rotate_deg": 0,
    "radius_mm": 0,
    "fill": "accent",
    "stroke": "none",
    "wobble": "none",
    "repeat": "none",
}
CIRCLE = {
    "kind": "circle",
    "origin": "top_left",
    "cx": 50,
    "cy": 50,
    "r": 5,
    "start_deg": 0,
    "end_deg": 360,
    "fill": "none",
    "stroke": {"color": "ink", "pt": 1, "dash_mm": []},
    "wobble": "none",
    "repeat": "none",
}
TEXT = {
    "kind": "text",
    "origin": "top_left",
    "x": 100,
    "y": 60,
    "text": "{title}",
    "font": "heading",
    "size_pt": 20,
    "leading": 1.2,
    "color": "h1",
    "align": "left",
    "width_mm": 0,
    "rotate_deg": 0,
    "case": "none",
    "word_space_em": 0,
    "letter_space": 0,
    "repeat": "none",
}


def _draw(
    layout: Mapping[str, Any],
    fonts: Any,
    area: str,
    *,
    canvas: tuple[float, float] = LETTER,
    fields: Mapping[str, str] = FIELDS,
    cycle_index: int = 0,
    variant: str | None = None,
) -> str:
    return draw_decoration(
        layout,
        area,
        canvas,
        "es",
        fonts,
        fields,
        cycle_index=cycle_index,
        variant=variant,
    )


def _with(
    layouts: Mapping[str, Mapping[str, Any]], area: str, *items: Any
) -> dict[str, Any]:
    """Return the handwritten layout whose ``area`` holds only ``items``."""
    return edited(layouts["handwritten"], {f"decorations.{area}": list(items)})


def _style_of(html: str) -> dict[str, str]:
    """Return the declarations of the one text block of ``html``."""
    match = re.search(r'<div style="([^"]+)">', html)
    assert match is not None
    return dict(part.split(":", 1) for part in match.group(1).split(";"))


def _counts(shapes: tuple[Any, ...]) -> tuple[int, int]:
    kinds = [type(shape).__name__ for shape in shapes]
    return len(kinds) - kinds.count("Text"), kinds.count("Text")


@pytest.mark.parametrize("area", SHEET_AREAS)
@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_every_shape_the_door_resolves_is_drawn(
    layout_id: str,
    area: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts[layout_id]
    shapes = resolve_decorations(layout, area, LETTER, "es", 0, None, FIELDS)

    html = _draw(layout, fonts[layout_id], area)

    flat, texts = _counts(shapes)
    drawn = len(re.findall(r"<(?:polyline|polygon|circle) ", html))
    assert drawn == flat
    assert html.count("font-family:var(--epy-font-") == texts
    assert html.startswith(
        f'<div class="epy-decoration epy-decoration-{area}"'
    )
    assert (html.count("<svg") == 0) is (flat == 0)


def test_only_three_layouts_declare_any_decoration(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    declared = {
        layout_id
        for layout_id, layout in layouts.items()
        if any(
            resolve_decorations(layout, area, LETTER, "es", 0, None, FIELDS)
            for area in SHEET_AREAS
        )
    }

    assert declared == set(DECORATED)


@pytest.mark.parametrize("layout_id", DECORATED)
def test_a_declared_sheet_has_the_canvas_size_and_one_svg_per_run(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    html = _draw(layouts[layout_id], fonts[layout_id], "page")

    assert "width:215.9mm;height:279.4mm" in html
    assert 'viewBox="0 0 215.9 279.4"' in html
    assert 'width="215.9mm" height="279.4mm"' in html


@pytest.mark.parametrize("layout_id", ["corporate", "academic", "technical"])
def test_a_layout_with_no_decoration_draws_an_empty_canvas(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    html = _draw(layouts[layout_id], fonts[layout_id], "cover")

    assert html == (
        '<div class="epy-decoration epy-decoration-cover" '
        'style="position:relative;width:215.9mm;height:279.4mm"></div>'
    )


def test_the_section_break_canvas_is_the_text_width_by_its_strip(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    assert section_break_canvas(layouts["handwritten"], TEXT_WIDTH) == (
        TEXT_WIDTH,
        layouts["handwritten"]["decorations"]["section_break"]["height_mm"],
    )
    assert section_break_canvas(layouts["corporate"], TEXT_WIDTH) == (
        TEXT_WIDTH,
        0.0,
    )


@pytest.mark.parametrize("layout_id", DECORATED)
def test_the_section_break_is_drawn_on_its_strip(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts[layout_id]
    canvas = section_break_canvas(layout, TEXT_WIDTH)
    shapes = resolve_decorations(
        layout, "section_break", canvas, "es", 0, None, FIELDS
    )

    html = _draw(layout, fonts[layout_id], "section_break", canvas=canvas)

    assert _counts(shapes)[0] == len(
        re.findall(r"<(?:polyline|polygon|circle) ", html)
    )
    assert f"width:{drawer.num(TEXT_WIDTH)}mm" in html


def test_every_fitted_shape_of_handwritten_is_drawn_at_its_own_size(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = layouts["handwritten"]
    fitted = layout["decorations"]["fitted"]
    assert sorted(fitted) == [
        "mark_caution",
        "mark_important",
        "mark_note",
        "mark_tip",
        "mark_warning",
    ]

    for name, shape in fitted.items():
        size = fitted_canvas(layout, name)
        html = _draw(
            layout,
            fonts["handwritten"],
            "fitted",
            canvas=size,
            variant=name,
        )

        assert size == (shape["w_mm"], shape["h_mm"])
        assert f"epy-decoration-fitted epy-fitted-{name}" in html
        assert "<polyline" in html or "<circle" in html


def test_a_fitted_shape_the_layout_lacks_is_refused_by_its_path(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    with pytest.raises(
        door().LayoutError, match=r"decorations\.fitted\.mark_x\.w_mm"
    ):
        fitted_canvas(layouts["handwritten"], "mark_x")


def test_an_unknown_fitted_shape_is_refused_by_name(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    with pytest.raises(door().DecorationError, match="no_such_shape"):
        _draw(
            layouts["handwritten"],
            fonts["handwritten"],
            "fitted",
            canvas=(6.0, 6.0),
            variant="no_such_shape",
        )


def test_an_unknown_area_is_refused_by_name(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    with pytest.raises(
        door().DecorationError, match="unknown decoration area"
    ):
        _draw(layouts["handwritten"], fonts["handwritten"], "margin")


# --- the shapes, one kind at a time -----------------------------------------


def test_a_line_is_a_polyline_with_its_pen_in_millimetres(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", LINE)
    fonts = resolve_style_fonts(layout)

    html = _draw(layout, fonts, "cover")

    accent = "#{:02X}{:02X}{:02X}".format(*layout["palette"]["accent"])
    assert (
        f'<polyline points="10,20 110,20" fill="none" stroke="{accent}" '
        'stroke-width="0.706" stroke-linecap="round" '
        'stroke-linejoin="round" stroke-dasharray="3 1"/>'
    ) in html


def test_a_filled_rectangle_is_a_polygon_without_a_pen(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", RECT)

    html = _draw(layout, resolve_style_fonts(layout), "cover")

    accent = "#{:02X}{:02X}{:02X}".format(*layout["palette"]["accent"])
    assert (
        f'<polygon points="10,30 30,30 30,40 10,40" fill="{accent}" '
        'stroke="none"/>'
    ) in html


def test_a_stroked_circle_is_a_circle_without_a_fill(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", CIRCLE)

    html = _draw(layout, resolve_style_fonts(layout), "cover")

    assert '<circle cx="50" cy="50" r="5" fill="none" stroke="#' in html
    assert 'stroke-width="0.353"' in html
    assert "stroke-dasharray" not in html


def test_shapes_keep_their_order_and_a_text_splits_the_svg_runs(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", LINE, TEXT, RECT)

    html = _draw(layout, resolve_style_fonts(layout), "cover")

    assert html.count("<svg") == 2
    assert (
        html.index("<polyline")
        < html.index("Memoria de calculo")
        < html.index("<polygon")
    )


# --- text --------------------------------------------------------------------


def test_a_text_takes_family_weight_size_leading_and_colour(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", TEXT)

    html = _draw(layout, resolve_style_fonts(layout), "cover")

    got = _style_of(html)
    h1 = "#{:02X}{:02X}{:02X}".format(*layout["palette"]["h1"])
    assert got["font-family"] == "var(--epy-font-heading)"
    assert got["font-weight"] == "var(--epy-weight-heading)"
    assert (got["font-size"], got["line-height"]) == ("20pt", "1.2")
    assert got["color"] == h1
    assert (got["position"], got["top"], got["margin"]) == (
        "absolute",
        "60mm",
        "0",
    )
    assert html.endswith(">Memoria de calculo</div></div>")


@pytest.mark.parametrize(
    ("align", "left", "origin", "justify"),
    [
        ("left", "100mm", "0 0", "flex-start"),
        ("center", "100mm", "0 0", "center"),
        ("right", "100mm", "0 0", "flex-end"),
    ],
)
def test_a_one_line_text_is_anchored_at_its_point(
    align: str,
    left: str,
    origin: str,
    justify: str,
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "align": align})

    got = _style_of(_draw(layout, resolve_style_fonts(layout), "cover"))

    assert (got["left"], got["width"], got["transform-origin"]) == (
        left,
        "0",
        origin,
    )
    assert (got["display"], got["justify-content"]) == ("flex", justify)
    assert got["white-space"] == "nowrap"
    assert "text-align" not in got


@pytest.mark.parametrize(
    ("align", "left", "origin"),
    [
        ("left", "100mm", "0mm 0"),
        ("center", "60mm", "40mm 0"),
        ("right", "20mm", "80mm 0"),
    ],
)
def test_a_wrapped_text_is_a_block_anchored_by_its_edge_or_middle(
    align: str,
    left: str,
    origin: str,
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "align": align, "width_mm": 80})

    got = _style_of(_draw(layout, resolve_style_fonts(layout), "cover"))

    assert (got["left"], got["width"], got["transform-origin"]) == (
        left,
        "80mm",
        origin,
    )
    assert got["text-align"] == align
    assert "display" not in got


def test_a_rotation_turns_counter_clockwise_about_the_anchor(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "rotate_deg": 12})

    got = _style_of(_draw(layout, resolve_style_fonts(layout), "cover"))

    assert got["transform"] == "rotate(-12deg)"


def test_a_text_without_rotation_has_no_transform(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", TEXT)

    got = _style_of(_draw(layout, resolve_style_fonts(layout), "cover"))

    assert "transform" not in got
    assert "text-transform" not in got
    assert "letter-spacing" not in got
    assert "word-spacing" not in got


def test_case_and_letter_space_are_declared(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(
        layouts, "cover", {**TEXT, "case": "upper", "letter_space": 5}
    )

    got = _style_of(_draw(layout, resolve_style_fonts(layout), "cover"))

    assert got["text-transform"] == "uppercase"
    assert got["letter-spacing"] == "0.05em"


def test_a_word_space_is_the_declared_width_less_the_fonts_own(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "word_space_em": 0.5})
    fonts = resolve_style_fonts(layout)
    regular = fonts.roles["heading"].faces["regular"]

    got = _style_of(_draw(layout, fonts, "cover"))

    own = drawer.space_advance_em(regular)
    assert got["word-spacing"] == f"{drawer.num(0.5 - own)}em"


def test_a_token_is_filled_and_escaped(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(
        layouts, "cover", {**TEXT, "text": "{author} <{page}> & {date}"}
    )

    html = _draw(layout, resolve_style_fonts(layout), "cover")

    assert ">A. Autor &lt;7&gt; &amp; 2026-12-14</div>" in html


def test_a_text_picks_its_language(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    text = {"es": "Autor:", "en": "Author:"}
    layout = _with(layouts, "cover", {**TEXT, "text": text})
    fonts = resolve_style_fonts(layout)

    spanish = _draw(layout, fonts, "cover")
    english = draw_decoration(layout, "cover", LETTER, "en", fonts, FIELDS)

    assert ">Autor:</div>" in spanish
    assert ">Author:</div>" in english


def test_a_token_with_no_field_is_refused_by_name(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "text": "{title} {version}"})
    fields = {"title": "T"}

    with pytest.raises(door().DecorationError) as caught:
        _draw(layout, resolve_style_fonts(layout), "cover", fields=fields)

    assert "decorations.cover" in str(caught.value)
    assert "{version}" in str(caught.value)


def test_a_primitive_gated_on_a_missing_field_is_left_out(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    gated = {**TEXT, "text": "{offer_number}", "when": "offer_number"}
    layout = _with(layouts, "cover", gated)
    fonts = resolve_style_fonts(layout)

    absent = _draw(layout, fonts, "cover", fields={})
    blank = _draw(layout, fonts, "cover", fields={"offer_number": ""})
    present = _draw(layout, fonts, "cover")

    assert absent == blank
    assert "OF-2026-1" not in absent
    assert ">OF-2026-1</div>" in present


def test_a_character_the_role_font_lacks_is_set_in_the_companion(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "text": "{title}"})
    fonts = resolve_style_fonts(layout)

    html = _draw(layout, fonts, "cover", fields={**FIELDS, "title": "xφy"})

    assert 'x<span class="epy-companion">φ</span>y</div>' in html


def test_a_character_no_font_has_is_refused_naming_it(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    layout = _with(layouts, "cover", {**TEXT, "text": "{title}"})
    fonts = resolve_style_fonts(layout)

    with pytest.raises(door().MissingGlyphError, match="U\\+4E2D"):
        _draw(layout, fonts, "cover", fields={**FIELDS, "title": "ok \u4e2d"})


# --- every decoration key changes the drawing --------------------------------


def test_the_seed_changes_the_hand_drawn_strokes(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = layouts["handwritten"]
    seed = layout["decorations"]["seed"]
    seeded = edited(layout, {"decorations.seed": seed + 1})

    assert _draw(layout, fonts["handwritten"], "cover") != _draw(
        seeded, fonts["handwritten"], "cover"
    )


def test_the_cycle_recolours_the_chapter_opener_by_turn(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = layouts["creative"]
    first = _draw(layout, fonts["creative"], "chapter_opener")
    second = _draw(layout, fonts["creative"], "chapter_opener", cycle_index=1)
    wrapped = _draw(
        layout,
        fonts["creative"],
        "chapter_opener",
        cycle_index=len(layout["decorations"]["cycle"]),
    )
    cycle = list(layout["decorations"]["cycle"])
    changed = edited(layout, {"decorations.cycle": cycle[::-1]})

    assert first != second
    assert first == wrapped
    assert first != _draw(changed, fonts["creative"], "chapter_opener")


@pytest.mark.parametrize("area", ["cover", "chapter_opener", "page"])
def test_dropping_a_primitive_changes_the_drawing(
    area: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts["creative"]
    path = (
        "decorations.chapter_opener.primitives"
        if area == "chapter_opener"
        else f"decorations.{area}"
    )
    parts = path.split(".")
    items = layout
    for part in parts:
        items = items[part]
    fewer = edited(layout, {path: list(items)[:-1]})

    assert _draw(layout, fonts["creative"], area) != _draw(
        fewer, fonts["creative"], area
    )


def test_the_section_break_height_and_primitives_change_the_drawing(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = layouts["handwritten"]
    strip = layout["decorations"]["section_break"]
    base = _draw(
        layout,
        fonts["handwritten"],
        "section_break",
        canvas=section_break_canvas(layout, TEXT_WIDTH),
    )
    taller = edited(
        layout, {"decorations.section_break.height_mm": strip["height_mm"] + 2}
    )
    fewer = edited(
        layout,
        {
            "decorations.section_break.primitives": list(strip["primitives"])[
                :-1
            ]
        },
    )

    assert section_break_canvas(taller, TEXT_WIDTH)[1] == (
        strip["height_mm"] + 2
    )
    assert base != _draw(
        taller,
        fonts["handwritten"],
        "section_break",
        canvas=section_break_canvas(taller, TEXT_WIDTH),
    )
    assert base != _draw(
        fewer,
        fonts["handwritten"],
        "section_break",
        canvas=section_break_canvas(fewer, TEXT_WIDTH),
    )


@pytest.mark.parametrize("key", ["w_mm", "h_mm"])
def test_the_size_of_a_fitted_shape_is_the_canvas_it_asks_for(
    key: str, layouts: Mapping[str, Mapping[str, Any]]
) -> None:
    layout = layouts["handwritten"]
    shape = layout["decorations"]["fitted"]["mark_note"]
    changed = edited(
        layout, {f"decorations.fitted.mark_note.{key}": shape[key] + 1}
    )

    before = fitted_canvas(layout, "mark_note")
    after = fitted_canvas(changed, "mark_note")

    assert before != after
    assert after == (
        shape["w_mm"] + (key == "w_mm"),
        shape["h_mm"] + (key == "h_mm"),
    )


def test_the_primitives_of_a_fitted_shape_change_the_drawing(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = layouts["handwritten"]
    shape = layout["decorations"]["fitted"]["mark_note"]
    size = fitted_canvas(layout, "mark_note")
    fewer = edited(
        layout,
        {
            "decorations.fitted.mark_note.primitives": list(
                shape["primitives"]
            )[:-1]
        },
    )

    font = fonts["handwritten"]
    whole = _draw(layout, font, "fitted", canvas=size, variant="mark_note")
    fewer_drawn = _draw(
        fewer, font, "fitted", canvas=size, variant="mark_note"
    )
    assert whole != fewer_drawn


# --------------------------------------------------------------------------- #
# Flow art: the opening and per-page drawings a flow format takes from its
# identity (decorations.flow), merged by the owner into the composed style.
# --------------------------------------------------------------------------- #
FLOW_FIELDS = {
    "title": "Revista de ingenieria",
    "subtitle": "Edicion especial",
    "author": "A. Autor",
    "date": "2026-12-14",
    "page": "7",
    "short_title": "Revista",
    "section": "Estructuras",
}
GAP = "decorations.flow.pull_quote.gap_mm"
BIG = "decorations.flow.big_number.size_pt"


def _composed(
    layout_id: str, format_id: str = "magazine"
) -> Mapping[str, Any]:
    layout = door().load_layout(layout_id)
    return door().compose_style(
        layout, door().load_document_profile(format_id)
    )


def _flow(layout_id: str, part: str, page_index: int = 0) -> Any:
    style = _composed(layout_id)
    return drawer.draw_flow_art(
        style,
        part,
        door().page_size_mm(style),
        "es",
        resolve_style_fonts(door().load_layout(layout_id)),
        FLOW_FIELDS,
        page_index=page_index,
    )


@pytest.mark.parametrize("part", ["opening", "folio"])
def test_the_art_of_creative_draws_every_declared_shape(part: str) -> None:
    style = _composed("creative")
    declared = style["composition"][part]["primitives"]
    layout_art = door().load_layout("creative")["decorations"]["flow"][part]
    assert [dict(p) for p in declared] == [dict(p) for p in layout_art]

    art = _flow("creative", part)

    shapes = door().resolve_opening if part == "opening" else None
    resolved = (
        shapes(style, door().page_size_mm(style), "es")
        if shapes
        else door().resolve_folio(style, door().page_size_mm(style), "es", 0)
    )
    texts = [s for s in resolved if isinstance(s, door().Text)]
    assert art.html.count("<svg") >= 1
    assert art.html.count("<div style=") == len(texts)
    assert f"epy-decoration-flow-{part}" in art.html


def test_the_opening_fills_its_tokens_and_keeps_the_family_variables() -> None:
    html = _flow("creative", "opening").html

    assert "{title}" not in html and "{subtitle}" not in html
    assert "Edicion especial" in html
    assert "var(--epy-font-heading)" in html
    assert "var(--epy-font-header-footer)" in html
    assert "rotate(" in html


def test_the_folio_turns_with_the_page_it_is_given() -> None:
    first = _flow("creative", "folio", 0).html
    later = drawer.draw_flow_art(
        _composed("creative"),
        "folio",
        door().page_size_mm(_composed("creative")),
        "es",
        resolve_style_fonts(door().load_layout("creative")),
        {**FLOW_FIELDS, "page": "8"},
        page_index=1,
    ).html

    assert "ESTRUCTURAS" in first.upper()
    assert first != later


def test_the_creative_flow_art_leaves_nothing_declared_undrawn() -> None:
    art = _flow("creative", "opening")

    assert art.undrawn == ()
    assert "data-epy-undrawn" not in art.html


def test_what_this_engine_does_not_draw_is_reported_and_marked(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    missed = (
        Undrawn(GAP, "a reason", "X9"),
        Undrawn(BIG, "another reason", "X9"),
    )
    monkeypatch.setattr(drawer, "undrawn", lambda style: missed)

    art = _flow("creative", "opening")

    assert [u.path for u in art.undrawn] == [GAP, BIG]
    assert all(u.reason and u.stage for u in art.undrawn)
    assert f'data-epy-undrawn="{GAP} {BIG}"' in art.html


def test_an_identity_that_declares_no_flow_art_reports_nothing() -> None:
    style = _composed("corporate")
    art = drawer.draw_flow_art(
        style,
        "folio",
        door().page_size_mm(style),
        "es",
        resolve_style_fonts(door().load_layout("corporate")),
        FLOW_FIELDS,
    )

    assert art.undrawn == ()
    assert "data-epy-undrawn" not in art.html


@pytest.mark.parametrize("layout_id", ["corporate", "handwritten"])
def test_the_private_identities_are_drawn_by_the_owners_own_art(
    layout_id: str,
) -> None:
    style = _composed(layout_id)
    layout = door().load_layout(layout_id)

    assert "flow" not in layout["decorations"]
    for part in ("opening", "folio"):
        art = _flow(layout_id, part)
        assert art.undrawn == ()
        owner = (
            door().resolve_opening(style, door().page_size_mm(style), "es")
            if part == "opening"
            else door().resolve_folio(
                style, door().page_size_mm(style), "es", 0
            )
        )
        assert art.html.count("<polygon") + art.html.count(
            "<circle"
        ) + art.html.count("<polyline") == sum(
            1 for s in owner if not isinstance(s, door().Text)
        )


def test_an_unknown_part_is_refused_by_name() -> None:
    with pytest.raises(door().DecorationError, match="part 'cover'"):
        _flow("creative", "cover")


def test_a_style_that_is_not_a_flow_composition_is_refused() -> None:
    style = _composed("creative", "report")

    with pytest.raises(door().CompositionError):
        drawer.draw_flow_art(
            style,
            "opening",
            door().page_size_mm(style),
            "es",
            resolve_style_fonts(door().load_layout("creative")),
            FLOW_FIELDS,
        )


def test_a_token_the_fields_do_not_carry_is_refused() -> None:
    style = _composed("creative")
    fields = {k: v for k, v in FLOW_FIELDS.items() if k != "title"}

    with pytest.raises(door().DecorationError, match=r"\{title\}"):
        drawer.draw_flow_art(
            style,
            "opening",
            door().page_size_mm(style),
            "es",
            resolve_style_fonts(door().load_layout("creative")),
            fields,
        )


def test_a_page_composition_is_one_more_entry_of_the_parts_table(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    style = _composed("creative")
    seen: list[int] = []

    def turned(
        flow_style: Mapping[str, Any],
        canvas: tuple[float, float],
        language: str,
        page_index: int,
    ) -> tuple[Any, ...]:
        seen.append(page_index)
        return door().resolve_folio(flow_style, canvas, language, page_index)

    monkeypatch.setitem(drawer.FLOW_PARTS, "turn", turned)
    art = drawer.draw_flow_art(
        style,
        "turn",
        door().page_size_mm(style),
        "es",
        resolve_style_fonts(door().load_layout("creative")),
        FLOW_FIELDS,
        page_index=3,
    )

    assert seen == [3]
    assert "epy-decoration-flow-turn" in art.html
    assert art.undrawn == ()


def test_the_folio_art_turns_through_the_declared_compositions() -> None:
    style = _composed("creative")
    turns = len(style["composition"]["folio"]["compositions"])

    pages = [
        _flow("creative", "folio", index).html for index in range(turns + 1)
    ]

    assert turns > 1
    assert pages[0] != pages[1]
    assert pages[0] == pages[turns]
