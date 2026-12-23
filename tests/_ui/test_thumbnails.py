"""The miniature pages: size, structure, distinguishability and refusals."""

from __future__ import annotations

import dataclasses
import itertools
from pathlib import Path

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from PySide6.QtCore import QSize  # noqa: E402
from PySide6.QtGui import QImage, QPixmap  # noqa: E402

from epy_export._core._styles import _appearance as ap  # noqa: E402
from epy_export._ui import _thumbnails as th  # noqa: E402

IDENTITIES = ap.identity_ids()
FORMATS = ap.format_ids()
SIZE = QSize(136, 176)


@pytest.fixture(scope="module", autouse=True)
def qt_app(qt_session_app):
    return qt_session_app


def _gray(pixmap: QPixmap) -> bytes:
    image = pixmap.toImage().convertToFormat(QImage.Format.Format_Grayscale8)
    return bytes(image.constBits())


def _distance(a: QPixmap, b: QPixmap) -> float:
    ga, gb = _gray(a), _gray(b)
    return sum(abs(x - y) for x, y in zip(ga, gb, strict=True)) / len(ga)


def _ink(pixmap: QPixmap) -> int:
    """Count the pixels that are neither transparent nor page white."""
    image = pixmap.toImage()
    return sum(
        1
        for y in range(image.height())
        for x in range(image.width())
        if image.pixelColor(x, y).alpha()
        and image.pixelColor(x, y).lightness() < 245
    )


@pytest.mark.parametrize("identity", IDENTITIES)
def test_an_identity_thumbnail_has_the_asked_size_and_ink(
    identity: str,
) -> None:
    pixmap = th.identity_thumbnail(identity, SIZE)
    assert pixmap.size() == SIZE
    assert _ink(pixmap) > 400


@pytest.mark.parametrize("format_id", FORMATS)
def test_a_format_thumbnail_has_the_asked_size_and_ink(format_id: str) -> None:
    pixmap = th.format_thumbnail(format_id, QSize(90, 120))
    assert pixmap.size() == QSize(90, 120)
    assert _ink(pixmap) > 300


def test_the_default_sizes_are_the_published_constants() -> None:
    assert th.identity_thumbnail(IDENTITIES[0]).size() == th.IDENTITY_THUMBNAIL
    assert th.format_thumbnail(FORMATS[0]).size() == th.FORMAT_THUMBNAIL


def test_any_two_identities_differ_in_colour_and_in_grey_scale() -> None:
    pixmaps = {i: th.identity_thumbnail(i, SIZE) for i in IDENTITIES}
    for a, b in itertools.combinations(IDENTITIES, 2):
        assert pixmaps[a].toImage() != pixmaps[b].toImage(), (a, b)
        assert _distance(pixmaps[a], pixmaps[b]) > 0.4, (a, b)


def test_any_two_formats_differ_in_grey_scale() -> None:
    pixmaps = {f: th.format_thumbnail(f, SIZE) for f in FORMATS}
    for a, b in itertools.combinations(FORMATS, 2):
        assert _distance(pixmaps[a], pixmaps[b]) > 0.4, (a, b)


def test_the_thumbnail_follows_the_size_it_is_asked_for() -> None:
    small = th.identity_thumbnail("classic", QSize(68, 88))
    large = th.identity_thumbnail("classic", QSize(272, 352))
    assert small.size() == QSize(68, 88) and large.size() == QSize(272, 352)


def test_unknown_ids_raise_the_named_error() -> None:
    with pytest.raises(ap.AppearanceError, match="unknown identity 'nope'"):
        th.identity_thumbnail("nope", SIZE)
    with pytest.raises(ap.AppearanceError, match="unknown format 'nope'"):
        th.format_thumbnail("nope", SIZE)


def test_a_font_file_qt_cannot_load_is_refused_by_name(tmp_path: Path) -> None:
    bogus = tmp_path / "not-a-font.ttf"
    bogus.write_bytes(b"not a font")
    with pytest.raises(
        ap.AppearanceError, match="could not load the font file"
    ):
        th._family(bogus)


def _variant(look: ap.IdentityLook, **table: object) -> ap.IdentityLook:
    return dataclasses.replace(
        look, table=dataclasses.replace(look.table, **table)
    )


def test_table_styles_draw_differently() -> None:
    base = ap.identity_look("academic")
    drawn = {
        key: th.draw_identity(_variant(base, **change), SIZE).toImage()
        for key, change in {
            "booktabs": {
                "rules": "booktabs",
                "head_style": "fill",
                "stripe": True,
            },
            "horizontal": {
                "rules": "horizontal",
                "head_style": "rule",
                "stripe": False,
            },
            "grid": {"rules": "grid", "head_style": "rule", "stripe": False},
        }.items()
    }
    assert len({id(v) for v in drawn.values()}) == 3
    assert drawn["booktabs"] != drawn["horizontal"] != drawn["grid"]


def test_heading_alignment_and_numbering_change_the_page() -> None:
    base = ap.identity_look("academic")
    right = dataclasses.replace(
        base,
        headings=(
            dataclasses.replace(base.headings[0], align="right"),
            *base.headings[1:],
        ),
        numbering=True,
    )
    plain = th.draw_identity(base, SIZE).toImage()
    assert th.draw_identity(right, SIZE).toImage() != plain


def test_a_look_without_header_and_footer_rules_has_fewer_strokes() -> None:
    base = ap.identity_look("technical")
    bare = dataclasses.replace(base, header_rule_pt=0.0, footer_rule_pt=0.0)
    assert (
        th.draw_identity(bare, SIZE).toImage()
        != th.draw_identity(base, SIZE).toImage()
    )


def test_a_text_decoration_without_width_still_draws_a_bar() -> None:
    base = ap.identity_look("academic")
    text = ap.Shape(
        "text", ((20.0, 20.0),), (10, 10, 10), None, 0.0, 0.0, 12.0, 0.0
    )
    marked = dataclasses.replace(base, shapes=(text,))
    assert (
        th.draw_identity(marked, SIZE).toImage()
        != th.draw_identity(base, SIZE).toImage()
    )


def test_a_flow_without_side_captions_or_rules_draws() -> None:
    base = ap.format_look("magazine")
    plain = dataclasses.replace(base, side_caption=False)
    assert (
        th.draw_format(plain, SIZE).toImage()
        != th.draw_format(base, SIZE).toImage()
    )


def test_a_custom_thumbnail_is_its_identity_plus_the_theme_chips() -> None:
    tile = ap.CustomTile("mine", "Mine", "corporate", ("#FF0000", "#00FF00"))
    base = th.identity_thumbnail("corporate", SIZE)
    custom = th.custom_thumbnail(tile, SIZE)

    assert custom.size() == SIZE
    assert custom.toImage() != base.toImage()
    assert custom.toImage().pixelColor(5, SIZE.height() - 5).red() == 255
    bare = th.custom_thumbnail(
        ap.CustomTile("bare", "Bare", "corporate", ()), SIZE
    )
    assert bare.toImage() == base.toImage()
    assert th.custom_thumbnail(tile).size() == th.IDENTITY_THUMBNAIL


def test_a_chrome_only_palette_is_drawn_from_its_chips_alone() -> None:
    chips = ("#0B6F88", "#14A3C7", "#FFFFFF")
    tile = ap.CustomTile("craft", "Craft", "", chips)

    image = th.custom_thumbnail(tile, SIZE).toImage()

    assert image.size() == SIZE
    assert image.pixelColor(SIZE.width() // 2, 2).name() == "#0b6f88"
    assert image.pixelColor(SIZE.width() - 3, SIZE.height() // 2).name() == (
        "#ffffff"
    )


def _logo_look(align: str) -> ap.FormatLook:
    base = ap.format_look("quotation")
    logo = ap.FormBlock(
        "logo", 0.0, align, 0.0, 3.0, 0.0, 0, 0.0, (), 16.0, 0.0, 0.0
    )
    return dataclasses.replace(base, blocks=(logo, *base.blocks))


def test_a_form_logo_draws_a_placeholder_on_its_side() -> None:
    left = th.draw_format(_logo_look("left"), SIZE).toImage()
    right = th.draw_format(_logo_look("right"), SIZE).toImage()
    assert left != right
    plain = th.draw_format(ap.format_look("quotation"), SIZE).toImage()
    assert left != plain


def test_a_form_block_it_cannot_draw_is_refused_by_name() -> None:
    base = ap.format_look("quotation")
    odd = ap.FormBlock(
        "hologram", 0.0, "left", 0.0, 0.0, 0.0, 0, 0.0, (), 0.0, 0.0, 0.0
    )
    look = dataclasses.replace(base, blocks=(odd,))
    with pytest.raises(ap.AppearanceError, match="'hologram' is not drawable"):
        th.draw_format(look, SIZE)


def test_a_form_draws_its_payment_accounts_as_a_titled_table() -> None:
    base = ap.format_look("quotation")
    plain = tuple(b for b in base.blocks if b.kind != "accounts")
    accounts = ap._form_block(
        {
            "kind": "accounts",
            "size_pt": 9,
            "space_after_mm": 4,
            "column_pad_pt": 3,
            "columns": [{"width_fraction": 0.5}, {"width_fraction": 0.5}],
        }
    )
    without = dataclasses.replace(base, blocks=plain)
    with_accounts = dataclasses.replace(base, blocks=(*plain, accounts))
    size = 9 * th.POINT_MM
    rows = 1 + th.ACCOUNT_ROWS
    assert th._form_height(accounts, 1.0) == pytest.approx(
        size * 1.25 + 1.0 + rows * size * 1.9 + 4.0
    )
    assert (
        th.draw_format(with_accounts, SIZE).toImage()
        != th.draw_format(without, SIZE).toImage()
    )


def test_a_two_column_fields_block_draws_both_columns() -> None:
    base = ap.format_look("quotation")
    fields = next(b for b in base.blocks if b.kind == "fields")
    one = dataclasses.replace(fields, columns=1)
    two = dataclasses.replace(fields, columns=2)
    looks = [
        dataclasses.replace(
            base,
            blocks=tuple(f if b.kind == "fields" else b for b in base.blocks),
        )
        for f in (one, two)
    ]
    assert (
        th.draw_format(looks[0], SIZE).toImage()
        != th.draw_format(looks[1], SIZE).toImage()
    )


def test_item_padding_and_form_paragraph_gap_change_the_drawing() -> None:
    base = ap.format_look("quotation")
    wide = tuple(
        dataclasses.replace(b, pad_pt=b.pad_pt + 8.0)
        if b.kind == "items"
        else b
        for b in base.blocks
    )
    gap = dataclasses.replace(base, block_parskip_pt=base.block_parskip_pt + 6)
    ref = th.draw_format(base, SIZE).toImage()
    padded = dataclasses.replace(base, blocks=wide)
    assert th.draw_format(padded, SIZE).toImage() != ref
    assert th.draw_format(gap, SIZE).toImage() != ref


def test_a_flow_format_miniature_shows_the_art_of_its_identity() -> None:
    bare = th.format_thumbnail("magazine", SIZE)
    creative = th.format_thumbnail("magazine", SIZE, "creative")
    classic = th.format_thumbnail("magazine", SIZE, "classic")

    assert creative.size() == SIZE
    assert creative.toImage() != bare.toImage()
    assert creative.toImage() != classic.toImage()
    assert _distance(creative, bare) > 1.0


def test_a_format_miniature_without_an_identity_is_what_it_was() -> None:
    assert (
        th.format_thumbnail("magazine", SIZE).toImage()
        == th.draw_format(ap.format_look("magazine"), SIZE).toImage()
    )
