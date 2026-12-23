"""The design vocabulary: blocks, disclosures and component CSS."""

from __future__ import annotations

import pytest

from epy_export._core._styles import _design
from epy_export._core._styles._chrome import ThemeDeclarationError

_VARS = {
    "bg": "#ffffff",
    "fg": "#222222",
    "heading-color": "#003366",
    "link": "#2a76dd",
    "border": "#d0d0d0",
    "bg-soft": "#f3f3f3",
    "font-family-headings": "Georgia",
    "callout-tip-border": "#1a7f37",
    "callout-tip-bg": "#dafbe1",
    "callout-caution-border": "#d1242f",
    "callout-caution-bg": "#ffebe9",
    "callout-warning-border": "#bf8700",
    "callout-warning-bg": "#fff8c5",
}
_ALL = _design.BASE_BLOCKS + _design.STATUS_BLOCKS


def test_every_block_has_a_label_a_skeleton_and_a_token() -> None:
    assert len(_ALL) == 10
    for kind in _ALL:
        skeleton, token = _design.design_block(kind, _ALL)
        assert skeleton.strip()
        assert token in skeleton
    assert list(_design.block_labels(_ALL)) == list(_ALL)


def test_a_block_the_caller_does_not_publish_is_refused_by_name() -> None:
    with pytest.raises(_design.DesignBlockError, match="verdict"):
        _design.design_block("verdict", _design.BASE_BLOCKS)
    with pytest.raises(_design.DesignBlockError, match="nope"):
        _design.block_labels(("nope",))


def test_disclosure_presets_render_a_disclosure_block() -> None:
    assert set(_design.DISCLOSURE_KINDS) == set(_design.DISCLOSURE_PRESETS)
    for kind in _design.DISCLOSURE_KINDS:
        skeleton, token = _design.disclosure_block(kind)
        assert "{.disclosure}" in skeleton
        assert token in skeleton
    with pytest.raises(_design.DesignBlockError, match="nope"):
        _design.disclosure_block("nope")


def test_the_sections_are_written_in_their_own_order() -> None:
    css = _design.design_css(
        _VARS,
        "t",
        scope=".reveal ",
        sections=("flow", "disclosure", "status", "components"),
    )

    markers = (
        ".reveal .lead",
        ".reveal .verdict",
        ".reveal .disclosure",
        ".reveal .figure-group",
    )
    positions = [css.index(marker) for marker in markers]
    assert positions == sorted(positions)
    assert "#2a76dd" in css
    assert "#1a7f37" in css


def test_a_scroll_box_exists_on_the_screen_and_never_in_print() -> None:
    """Chromium paints a scrollbar track and arrows in a printed PDF."""
    css = _design.design_css(_VARS, "t", scope="", sections=("flow",))

    outside, _, screen = css.partition("@media screen {")
    assert "overflow-x" not in outside
    assert screen.count("overflow-x: auto") == 3
    assert "@media print" not in css


def test_a_section_the_caller_leaves_out_is_not_written() -> None:
    css = _design.design_css(
        _VARS, "t", scope="", sections=("components", "disclosure")
    )

    assert "\n.card {" in css
    assert ".verdict" not in css
    assert ".figure-group" not in css


def test_a_theme_that_declares_no_background_is_refused() -> None:
    with pytest.raises(ThemeDeclarationError, match="'bare'.*'bg'"):
        _design.design_css({}, "bare", scope="", sections=("components",))


def test_the_status_section_needs_the_callout_colours() -> None:
    bare = {k: v for k, v in _VARS.items() if not k.startswith("callout")}

    with pytest.raises(ThemeDeclarationError, match="callout-tip-border"):
        _design.design_css(bare, "t", scope="", sections=("status",))


def test_an_unknown_section_is_refused_by_name() -> None:
    with pytest.raises(_design.DesignBlockError, match="'extra'"):
        _design.design_css(_VARS, "t", scope="", sections=("extra",))


def test_the_document_stylesheet_wraps_components_with_root_vars() -> None:
    plain = _design.document_css(_VARS, "t", sections=("components",))
    both = ("components", "status")
    status = _design.document_css(_VARS, "t", sections=both)

    assert "--bg: #ffffff;" in plain
    assert "--epy-primary: var(--link);" in plain
    assert "--epy-pass" not in plain
    assert "--epy-pass: var(--callout-tip-border);" in status
    assert ".card {" in plain


def test_a_deck_scales_its_big_figures() -> None:
    plain = _design.design_css(
        _VARS, "t", scope="", sections=("components",)
    )
    scaled = _design.design_css(
        _VARS, "t", scope="", sections=("components",), stat_scale=0.8
    )

    assert "font-size: 2.2em;" in plain
    assert "font-size: 1.8em;" in plain
    assert "calc(" not in plain
    assert "font-size: calc(2.2em * 0.8);" in scaled
    assert "font-size: calc(1.5em * 0.8);" in scaled
