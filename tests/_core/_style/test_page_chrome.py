"""The running header and footer, page breaks and captions of an identity."""

from __future__ import annotations

import dataclasses

import pytest

from epy_export._core._style import _door
from epy_export._core._style._page_chrome import (
    _content,
    _css_string,
    page_chrome_css,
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
