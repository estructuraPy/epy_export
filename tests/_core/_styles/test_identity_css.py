"""One call from ids to CSS: identity alone, with a format, and refusals."""

from __future__ import annotations

import hashlib
import json
import re
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import pytest

from epy_export._core._styles import _door
from epy_export._core._styles import _identity_css as module
from epy_export._core._styles._appearance import AppearanceError
from epy_export._core._styles._identity_css import (
    StyleError,
    identity_css,
    identity_css_parts,
)

from ._support import LAYOUT_IDS, declared


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_an_identity_alone_carries_faces_headings_tables_and_callouts(
    layout_id: str,
) -> None:
    css = identity_css(layout_id)

    assert "@font-face" in css
    assert "h1 {" in css
    assert "thead th" in css
    assert ".callout-note" in css
    assert "@page {\n  margin" not in css


def test_a_handwritten_table_is_set_in_the_table_font() -> None:
    css = identity_css("handwritten")

    assert declared(css, "table, th, td")["font-family"] == (
        "var(--epy-font-table)"
    )
    assert "--epy-font-table" in declared(css, ":root")


def test_a_page_format_adds_its_margins_and_composition() -> None:
    plain = identity_css("corporate")
    magazine = identity_css("corporate", "magazine")
    comic = identity_css("corporate", "comic")
    letter = identity_css("corporate", "letter")

    assert identity_css("corporate", "book").startswith(plain)
    assert not magazine.startswith(plain)
    assert "column-count: 2" in magazine
    assert "h2 + p::first-letter" in magazine
    assert "box-shadow" in comic
    assert "@page {\n  margin: " in letter
    assert "column-count" not in letter


def test_every_identity_composes_with_every_published_format() -> None:
    for layout_id in LAYOUT_IDS:
        for format_id in _door.list_document_profile_ids():
            assert identity_css(layout_id, format_id).endswith("}\n")


def test_an_unknown_identity_or_format_is_refused_by_name() -> None:
    with pytest.raises(AppearanceError, match="unknown identity 'nope'"):
        identity_css("nope")
    with pytest.raises(AppearanceError, match="unknown format 'nope'"):
        identity_css("corporate", "nope")


def test_a_treatment_the_translation_lacks_raises_the_named_error(
    monkeypatch: pytest.MonkeyPatch,
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    from ._support import edited

    broken = edited(layouts["corporate"], {"tables.rules": "dotted"})
    monkeypatch.setattr(module._door, "load_layout", lambda _i: broken)

    with pytest.raises(StyleError, match="tables.rules"):
        identity_css("corporate")


def test_a_composition_the_translation_lacks_raises_the_named_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ._support import edited, thaw

    layout = _door.load_layout("corporate")
    profile = edited(
        thaw(_door.load_document_profile("comic")),
        {"composition.mode": "spiral"},
    )
    monkeypatch.setattr(module, "_profile", lambda _f: profile)

    with pytest.raises(StyleError, match="composition.mode"):
        identity_css(layout["layout_id"], "comic")


DIGESTS = Path(__file__).with_name("private_identity_digests.json")
FONT_URL = re.compile(r'url\("file:///[^"]*/([^/"]+)"\)')


def _digest(identity_id: str, format_id: str | None) -> str:
    css = identity_css(identity_id, format_id)
    css = FONT_URL.sub(r'url("<font>/\1")', css)
    return hashlib.sha256(css.encode()).hexdigest()


def test_the_private_identities_keep_their_stylesheet_byte_for_byte() -> None:
    """``corporate`` and ``handwritten`` keep their essence.

    The digests were taken before the engine drew the flow devices (pull
    quote gap, big number) and cover each identity alone and composed with
    every page format; the font file directory is not part of the digest.
    The digests of ``corporate`` with comic, letter, magazine, memo and
    quotation were retaken when the stylesheet began to follow the heading
    numbering those formats declare (they number no heading). All digests
    were retaken when print typesetting changed for every identity: a scroll
    box only on screen, code blocks never justified, a justified body keeps
    its last line at the start and sets a paragraph holding code ragged;
    nothing else of either identity changed. The ``corporate`` digests were
    retaken once more when block code stopped being justified in a layout
    that declares no ``code.block`` (the rule had been written only beside
    the declared block size); ``handwritten`` declares one and is unchanged.
    """
    stored = json.loads(DIGESTS.read_text(encoding="utf-8"))
    formats = [None, *_door.list_document_profile_ids()]
    measured = {
        f"{identity}|{fmt or '-'}": _digest(identity, fmt)
        for identity in ("corporate", "handwritten")
        for fmt in formats
    }

    assert measured == stored


def test_an_identity_that_declares_the_flow_devices_draws_them() -> None:
    css = identity_css("creative", "magazine")
    quote = declared(css, "blockquote")
    gap = _door.load_layout("creative")["decorations"]["flow"]["pull_quote"][
        "gap_mm"
    ]

    assert quote["margin-top"] == quote["margin-bottom"] == f"{gap:g}mm"
    assert declared(css, ".epy-big-number")["font-size"] == "32pt"
    assert "margin-top" not in declared(
        identity_css("corporate", "magazine"), "blockquote"
    )


def test_a_format_that_numbers_no_heading_removes_the_counters() -> None:
    numbered = identity_css("creative")
    magazine = identity_css("creative", "magazine")
    book = identity_css("creative", "book")

    assert "counter" in numbered
    assert "counter" not in magazine
    assert "counter" in book


def test_the_parts_join_into_the_whole_stylesheet() -> None:
    structure, page = identity_css_parts("corporate", "magazine")

    assert structure + page == identity_css("corporate", "magazine")
    assert "column-count: 2" in page
    assert "column-count" not in structure


def test_an_identity_alone_has_no_page_part() -> None:
    structure, page = identity_css_parts("corporate")

    assert structure == identity_css("corporate")
    assert page == ""


def test_the_structure_of_a_format_follows_the_numbering_it_declares() -> None:
    plain, _ = identity_css_parts("creative")
    magazine, _ = identity_css_parts("creative", "magazine")

    assert "counter" in plain
    assert "counter" not in magazine
