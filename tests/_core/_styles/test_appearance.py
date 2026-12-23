"""What the appearance thumbnails read from epy_docs, and its refusals."""

from __future__ import annotations

import dataclasses
from types import MappingProxyType

import pytest

from epy_export._core._styles import _appearance as ap
from epy_export._core._styles import _door

IDENTITIES = (
    "academic",
    "classic",
    "corporate",
    "creative",
    "handwritten",
    "minimal",
    "professional",
    "scientific",
    "technical",
)
FORMATS = (
    "book",
    "comic",
    "letter",
    "magazine",
    "memo",
    "notebook",
    "paper",
    "quotation",
    "report",
)


def test_the_ids_are_the_ones_the_owner_publishes() -> None:
    assert ap.identity_ids() == tuple(_door.list_layout_ids())
    assert set(IDENTITIES) <= set(ap.identity_ids())
    assert set(FORMATS) == set(ap.format_ids())
    assert ap.format_ids() == _door.document_types()


def test_every_published_id_has_a_label_in_both_languages() -> None:
    for axis, ids in (
        (ap.IDENTITY, ap.identity_ids()),
        (ap.FORMAT, ap.format_ids()),
    ):
        for item in ids:
            assert ap.label(axis, item, "es")
            assert ap.label(axis, item, "en")
    assert ap.label(ap.IDENTITY, "academic", "es") == "Académico"
    assert ap.label(ap.FORMAT, "comic", "es") == "Cómic"
    assert ap.label(ap.FORMAT, "memo", "en") == "Memo"


def test_label_refuses_unknowns_by_name() -> None:
    with pytest.raises(ap.AppearanceError, match="unknown axis 'x'"):
        ap.label("x", "a", "es")
    with pytest.raises(ap.AppearanceError, match="unknown identity 'nope'"):
        ap.label(ap.IDENTITY, "nope", "es")
    with pytest.raises(ap.AppearanceError, match="unknown language 'fr'"):
        ap.label(ap.IDENTITY, "academic", "fr")


def test_the_names_are_the_owners_not_a_copy() -> None:
    assert ap.label(ap.IDENTITY, "corporate", "en") == (
        _door.layout_display_name("corporate", "en")
    )
    assert ap.label(ap.FORMAT, "book", "es") == (
        _door.document_profile_display_name("book", "es")
    )


def test_page_size_comes_from_the_owner() -> None:
    sized = {"page": {"size_mm": {"width_mm": 100, "height_mm": 150}}}
    assert _door.page_size_mm(sized) == (100.0, 150.0)
    assert _door.page_size_mm({"page": {"paper": "letter"}}) == (
        215.9,
        279.4,
    )


@pytest.mark.parametrize("identity", IDENTITIES)
def test_an_identity_look_carries_its_real_structure(identity: str) -> None:
    look = ap.identity_look(identity)
    assert look.identity_id == identity
    assert look.page_mm == (215.9, 279.4)
    assert [h.level for h in look.headings] == ["h1", "h2", "h3"]
    assert set(look.font_files) == {"heading", "body", "table", "code"}
    assert all(path.is_file() for path in look.font_files.values())
    assert len(look.series) >= 6


def test_identities_differ_in_what_the_page_shows() -> None:
    looks = {i: ap.identity_look(i) for i in IDENTITIES}
    assert len({look.page_rgb for look in looks.values()}) > 1
    assert len({look.headings[0].rule for look in looks.values()}) >= 3
    assert len({look.table.rules for look in looks.values()}) >= 2
    assert looks["classic"].shapes and not looks["academic"].shapes
    assert len(looks["handwritten"].shapes) > 100
    kinds = {s.kind for look in looks.values() for s in look.shapes}
    assert kinds == {"line", "poly", "circle", "text"}


def test_unknown_identity_and_format_are_refused_by_name() -> None:
    with pytest.raises(ap.AppearanceError, match="unknown identity 'nope'"):
        ap.identity_look("nope")
    with pytest.raises(ap.AppearanceError, match="unknown format 'nope'"):
        ap.format_look("nope")


def test_the_formats_declare_their_composition() -> None:
    modes = {f: ap.format_look(f).mode for f in FORMATS}
    assert modes == {
        "book": "columns",
        "notebook": "columns",
        "paper": "columns",
        "comic": "panels",
        "letter": "form",
        "magazine": "flow",
        "memo": "form",
        "quotation": "form",
        "report": "columns",
    }
    comic = ap.format_look("comic")
    rows = _door.load_document_profile("comic")["composition"]["rows"]
    assert len(comic.panels) == sum(len(row) for row in rows)
    assert comic.panel_rows == len(rows)
    assert comic.border_pt > 0 and comic.shadow_mm > 0
    magazine = ap.format_look("magazine")
    assert [len(c) for c in magazine.columns] == [2, 3, 2]
    owner = _door.load_document_profile("magazine")["composition"]
    assert magazine.opening_mm == float(owner["opening"]["reserve_mm"])
    assert magazine.opening_mm > 0 and magazine.side_caption
    letter = ap.format_look("letter")
    assert [b.kind for b in letter.blocks].count("body") == 1
    quotation = ap.format_look("quotation")
    kinds = {b.kind for b in quotation.blocks}
    assert {
        "text",
        "rule",
        "fields",
        "items",
        "totals",
        "body",
        "signature",
    } <= kinds
    items = next(b for b in quotation.blocks if b.kind == "items")
    declared = next(
        b
        for b in _door.load_document_profile("quotation")["composition"][
            "blocks"
        ]
        if b["kind"] == "items"
    )
    assert abs(sum(items.fractions) - 1.0) < 1e-9
    assert len(items.fractions) == len(declared["columns"])
    assert items.pad_pt == float(declared["column_pad_pt"])
    assert quotation.block_parskip_pt == float(
        _door.load_document_profile("quotation")["composition"][
            "block_parskip_pt"
        ]
    )
    assert ap.format_look("memo").block_parskip_pt >= 0.0
    report = ap.format_look("report")
    assert len(report.columns) == 1 and len(report.columns[0]) == 1
    assert 0 < report.columns[0][0][1] < report.page_mm[0]


def test_a_logo_block_takes_its_height_and_alignment() -> None:
    block = ap._form_block(
        {
            "kind": "logo",
            "height_mm": 16,
            "align": "right",
            "space_after_mm": 3,
        }
    )
    assert block.kind == "logo"
    assert (block.height_mm, block.align) == (16.0, "right")
    assert block.space_after_mm == 3.0


def test_a_form_block_of_an_unknown_kind_is_refused() -> None:
    with pytest.raises(ap.AppearanceError, match="form block kind 'hologram'"):
        ap._form_block({"kind": "hologram"})


def test_a_primitive_that_is_not_drawable_is_refused() -> None:
    with pytest.raises(ap.AppearanceError, match="'object' is not drawable"):
        ap._shape(object())


def _with_style(monkeypatch: pytest.MonkeyPatch, **changes: object) -> None:
    real = _door.compose_style

    def compose(layout, profile):  # noqa: ANN001, ANN202
        style = dict(real(layout, profile))
        style.update(changes)
        return MappingProxyType(style)

    ap.format_look.cache_clear()
    monkeypatch.setattr(_door, "compose_style", compose)


def test_a_paper_sets_two_plain_columns_apart_by_the_declared_gutter() -> None:
    paper = ap.format_look("paper")
    gutter = ap._read("thumbnail_columns")["plain_gutter_mm"]

    (first, second) = paper.columns[0]
    assert first[0] == 0.0
    assert second[0] == pytest.approx(first[1] + gutter)
    assert second[0] + second[1] == pytest.approx(
        paper.page_mm[0] - paper.margins_mm[2] - paper.margins_mm[3]
    )


def test_the_profile_tells_the_plain_formats_apart() -> None:
    seen = {
        f: (look.cover_variant, look.contents, look.two_sided)
        for f in ("report", "paper", "book", "notebook")
        for look in (ap.format_look(f),)
    }

    assert seen == {
        "report": ("page", True, False),
        "paper": ("title_block", False, False),
        "book": ("page", True, True),
        "notebook": ("page", False, False),
    }


def test_more_than_two_plain_columns_are_refused(monkeypatch) -> None:
    _with_style(
        monkeypatch,
        page=MappingProxyType(
            {
                "columns": 3,
                "two_sided": False,
                "paper": "letter",
                "margins_mm": MappingProxyType(
                    {"top": 1, "bottom": 1, "inner": 1, "outer": 1}
                ),
            }
        ),
    )
    try:
        with pytest.raises(ap.AppearanceError, match="3 plain columns"):
            ap.format_look("report")
    finally:
        ap.format_look.cache_clear()


def test_an_unknown_composition_mode_is_refused(monkeypatch) -> None:
    _with_style(monkeypatch, composition={"mode": "origami"})
    try:
        with pytest.raises(ap.AppearanceError, match="mode 'origami'"):
            ap.format_look("comic")
    finally:
        ap.format_look.cache_clear()


def test_the_look_is_immutable() -> None:
    look = ap.identity_look("academic")
    with pytest.raises(dataclasses.FrozenInstanceError):
        look.identity_id = "x"  # type: ignore[misc]


def test_item_column_fractions_are_shares_normalised_by_their_sum() -> None:
    block = ap._form_block(
        {
            "kind": "items",
            "size_pt": 9,
            "space_after_mm": 2,
            "column_pad_pt": 4,
            "columns": [
                {"width_fraction": 0.2},
                {"width_fraction": 0.2},
                {"width_fraction": 0.4},
            ],
        }
    )
    assert block.fractions == pytest.approx((0.25, 0.25, 0.5))
    assert block.pad_pt == 4.0


def test_a_fields_block_takes_the_height_of_its_longest_column() -> None:
    def row(column: int) -> dict[str, object]:
        return {"label": "L", "field": "f", "column": column}

    block = ap._form_block(
        {
            "kind": "fields",
            "rows": [row(0), row(0), row(0), row(1)],
            "column_count": 2,
            "column_gap_mm": 6,
            "label_width_mm": 26,
            "size_pt": 10,
            "space_after_mm": 4,
        }
    )
    assert (block.rows, block.columns) == (3, 2)
    single = ap._form_block(
        {
            "kind": "fields",
            "rows": [{"label": "L", "field": "f"}] * 4,
            "column_count": 1,
            "label_width_mm": 22,
            "size_pt": 10,
            "space_after_mm": 4,
        }
    )
    assert (single.rows, single.columns) == (4, 1)


def test_an_accounts_block_is_a_table_like_the_items() -> None:
    block = ap._form_block(
        {
            "kind": "accounts",
            "size_pt": 9,
            "space_after_mm": 4,
            "column_pad_pt": 3,
            "columns": [{"width_fraction": 0.3}, {"width_fraction": 0.1}],
        }
    )
    assert block.kind == "accounts"
    assert block.fractions == pytest.approx((0.75, 0.25))
    assert (block.pad_pt, block.size_pt, block.space_after_mm) == (
        3.0,
        9.0,
        4.0,
    )


def test_an_items_block_without_its_column_padding_is_refused() -> None:
    with pytest.raises(KeyError, match="column_pad_pt"):
        ap._form_block(
            {
                "kind": "items",
                "size_pt": 9,
                "space_after_mm": 2,
                "columns": [{"width_fraction": 0.5}],
            }
        )


def test_a_flow_format_carries_the_art_of_the_identity_it_is_drawn_with() -> (
    None
):
    bare = ap.format_look("magazine")
    creative = ap.format_look("magazine", "creative")

    assert bare.art == () and bare.page_rgb is None
    declared = _door.load_layout("creative")["decorations"]["flow"]
    assert len(creative.art) >= len(declared["opening"]) + len(
        declared["folio"]
    )
    assert creative.page_rgb == _door.role_rgb(
        _door.load_layout("creative"), "page"
    )
    assert {s.kind for s in creative.art} >= {"circle", "poly", "text"}
    assert dataclasses.replace(creative, art=(), page_rgb=None) == bare


def test_only_a_flow_format_takes_art_from_an_identity() -> None:
    assert ap.format_look("report", "creative").art == ()
    assert ap.format_look("comic", "creative").page_rgb is None


def test_an_unknown_identity_for_a_format_is_refused_by_name() -> None:
    with pytest.raises(ap.AppearanceError, match="unknown identity 'nope'"):
        ap.format_look("magazine", "nope")
