"""The declared citation styles and how a value resolves to one."""

from __future__ import annotations

from pathlib import Path

import pytest

from epy_export._core._markdown_writers._cite_style import (
    StyleError,
    StyleSet,
    load_styles,
)

CSL = (
    '<style xmlns="http://purl.org/net/xbiblio/csl"><info>'
    '<category citation-format="{fmt}"/></info></style>'
)


def test_the_fourteen_bundled_styles_are_declared() -> None:
    names = load_styles().names
    assert len(names) == 14
    assert {"ieee", "apa", "nature"} <= set(names)
    assert load_styles().default == "ieee"


def test_every_declared_style_validates() -> None:
    styles = load_styles()
    for name in styles.names:
        assert styles.style(name)["kind"] in {
            "numeric",
            "author-date",
            "author",
        }


def test_an_undeclared_style_is_named() -> None:
    with pytest.raises(StyleError, match="choose one of"):
        load_styles().style("nope")


def test_a_style_with_a_bad_kind_or_missing_template_is_refused() -> None:
    base = {
        "default_style": "x",
        "styles": {
            "bad_kind": {"kind": "weird"},
            "no_book": {"kind": "numeric", "article": []},
        },
    }
    styles = StyleSet(base)
    with pytest.raises(StyleError, match="kind 'weird'"):
        styles.style("bad_kind")
    with pytest.raises(StyleError, match="no template"):
        styles.style("no_book")


def test_terms_follow_the_language_and_default_to_english() -> None:
    styles = load_styles()
    assert styles.terms("es-CR")["and"] == "y"
    assert styles.terms("en")["and"] == "and"
    assert styles.terms("fr")["and"] == "and"


def test_entry_kinds_and_fields() -> None:
    styles = load_styles()
    assert styles.kind_of("inproceedings") == "chapter"
    assert styles.kind_of("unheard-of") == "misc"
    assert "journal" in styles.field_names("container")


def test_resolve_accepts_none_names_and_csl_files(tmp_path: Path) -> None:
    styles = load_styles()
    assert styles.resolve(None) == "ieee"
    assert styles.resolve(" APA ") == "apa"
    numeric = tmp_path / "n.csl"
    numeric.write_text(CSL.format(fmt="numeric"), encoding="utf-8")
    assert styles.resolve(numeric) == "ieee"
    author = tmp_path / "a.csl"
    author.write_text(CSL.format(fmt="author-date"), encoding="utf-8")
    assert styles.resolve(str(author)) == "apa"


def test_resolve_refuses_what_it_cannot_read(tmp_path: Path) -> None:
    styles = load_styles()
    with pytest.raises(StyleError, match="neither a declared name"):
        styles.resolve("missing-style")
    empty = tmp_path / "e.csl"
    empty.write_text(
        '<style xmlns="http://purl.org/net/xbiblio/csl"/>', encoding="utf-8"
    )
    with pytest.raises(StyleError, match="no citation-format"):
        styles.resolve(empty)
    odd = tmp_path / "o.csl"
    odd.write_text(CSL.format(fmt="strange"), encoding="utf-8")
    with pytest.raises(StyleError, match="not one of"):
        styles.resolve(odd)
