"""The running header and footer, page breaks and captions of an identity."""

from __future__ import annotations

import dataclasses

import pytest

from epy_export._core._styles import _door
from epy_export._core._styles._page_chrome import (
    _content,
    _css_string,
    page_chrome_css,
    page_chrome_data,
    page_sheet_mm,
    page_text_block,
)

FIELDS = {
    "project_code": "ESP-001",
    "short_title": "Memoria",
    "brand": "B",
    "chapter": "C",
    "revision": "R",
    "date": "D",
    "client": "K",
    "version": "V",
    "author": "A",
}


def _css(identity: str = "corporate", format_id: str = "report") -> str:
    return page_chrome_css(identity, format_id, language="es", fields=FIELDS)


def test_a_template_becomes_text_and_page_counters():
    folio = _content("{page} de {pages}")
    assert folio == 'counter(page) " de " counter(pages)'
    assert _content("{page}") == "counter(page)"
    assert _css_string('a"b\\c\nd') == '"a\\"b\\\\c\\A d"'


def test_the_footer_carries_the_folio_template_of_the_owner():
    css = _css()
    assert 'counter(page) " de " counter(pages)' in css
    assert '"ESP-001"' in css  # a project-data token reads its field


def test_an_empty_slot_with_a_rule_still_draws_the_rule():
    css = _css()
    top_center = css.split("@top-center", 1)[1].split("}", 1)[0]
    assert 'content: ""' in top_center and "border-bottom" in top_center


def test_the_first_page_is_silent_when_the_owner_says_so():
    assert "@page :first" in _css()


def test_a_heading_level_that_starts_a_page_breaks_before():
    assert "break-before: page" in _css()


def test_captions_follow_the_owners_position():
    css = _css()
    assert "figcaption" in css and "caption-side: bottom" in css
    assert "table > caption" in css and "caption-side: top" in css


def test_a_missing_project_field_is_refused_by_the_owner():
    with pytest.raises(Exception, match="project_code"):
        page_chrome_css("corporate", "report", language="es", fields={})


@pytest.mark.parametrize("identity", _door.list_layout_ids())
def test_every_identity_has_a_header_and_footer_sheet(identity):
    assert "@page" in _css(identity)


def test_a_first_page_the_owner_keeps_is_not_silenced(monkeypatch):
    real = _door.header_footer_spec

    def kept(style):
        return dataclasses.replace(real(style), first_page="keep")

    monkeypatch.setattr(_door, "header_footer_spec", kept)
    assert "@page :first" not in _css()


def test_the_sheet_and_margins_are_the_owners():
    css = _css()
    assert "size: 215.9mm 279.4mm;" in css
    assert "margin: 25mm 20mm 22mm 25mm;" in css  # top outer bottom inner


def test_a_two_sided_document_swaps_inner_and_outer_margins(monkeypatch):
    real = _door.pagination_spec

    def two_sided(style):
        return dataclasses.replace(real(style), two_sided=True)

    monkeypatch.setattr(_door, "pagination_spec", two_sided)
    css = _css()
    assert "@page :right { margin: 25mm 20mm 22mm 25mm; }" in css
    assert "@page :left { margin: 25mm 25mm 22mm 20mm; }" in css


def test_the_sheet_size_is_published_without_the_css():
    assert page_sheet_mm("corporate", "report") == (215.9, 279.4)


def test_the_chrome_data_is_the_identity_without_css():
    data = page_chrome_data(
        "corporate", "report", language="es", fields=FIELDS
    )
    assert data["footer"]["right"] == "{page} de {pages}"
    assert data["header"]["right"] == "ESP-001"
    assert data["first_page"] == "none"
    assert len(data["sheet_mm"]) == 2 and len(data["margins_mm"]) == 4
    assert data["header_rule_mm"] > 0 and data["font_pt"] > 0
    assert data["min_font_pt"] > 0
    assert all(isinstance(v, str) for v in data["header"].values())
    assert set(data["rule_rgb"]) <= set(range(256))


def test_a_picture_is_never_taller_than_the_text_block():
    css = _css()
    assert "max-height: calc(" in css and "object-fit: contain" in css


def test_the_text_block_is_the_sheet_less_its_side_margins():
    sheet, _ = page_sheet_mm("corporate", "report")
    margins = page_chrome_data(
        "corporate", "report", language="es", fields=FIELDS
    )["margins_mm"]
    width, size, smallest = page_text_block("corporate", "report")
    assert width == pytest.approx(sheet - margins[2] - margins[3])
    assert size > smallest > 0


def test_a_format_that_flows_in_columns_gives_one_column():
    full, _, _ = page_text_block("corporate", "report")
    column, _, _ = page_text_block("corporate", "magazine")
    assert column < full / 1.5
