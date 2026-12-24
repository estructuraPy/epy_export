"""One identity read through the owner's door."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

import pytest

from epy_export._core._styles._identity_read import read_identity


@dataclass
class _Identity:
    layout_id: str
    layout: Any
    fonts: dict[str, Any]


@dataclass
class _Fonts:
    family: str
    faces: dict[str, str]


class _Door:
    def load_layout(self, layout_id: str) -> dict[str, str]:
        return {"id": layout_id}

    def resolve_fonts(self, layout: dict[str, str]) -> SimpleNamespace:
        font = SimpleNamespace(family="Sans", faces={"regular": "r.ttf"})
        return SimpleNamespace(roles={"body": font})


def test_the_layout_and_every_font_role_are_read() -> None:
    identity = read_identity(_Door(), "corporate", _Identity, _Fonts)

    assert identity.layout_id == "corporate"
    assert identity.layout == {"id": "corporate"}
    assert identity.fonts["body"].family == "Sans"
    assert identity.fonts["body"].faces == {"regular": "r.ttf"}


def test_docs_asset_asks_the_door_by_id_and_returns_a_path():
    class Door:
        def resolve_asset(self, asset_id):
            return f"/x/{asset_id}.csl"

    from epy_export.epy_suite_connect import docs_asset

    assert docs_asset(Door(), "csl_ieee").name == "csl_ieee.csl"


def _options(meta, csl, tmp_path):
    from epy_export.epy_suite_connect import citation_options

    return citation_options(
        meta,
        tmp_path,
        style_keys=("citation-style", "csl"),
        resolve_doc_path=lambda value, base: tmp_path / value,
        resolve_csl=lambda value, base: csl,
        style_names=lambda: ("apa",),
    )


def test_citation_options_need_a_bibliography(tmp_path):
    assert _options({}, None, tmp_path) == (None, None)


def test_citation_options_refuse_an_unresolved_bibliography(tmp_path):
    from epy_export.epy_suite_connect import citation_options

    got = citation_options(
        {"bibliography": "x.bib"},
        tmp_path,
        style_keys=("csl",),
        resolve_doc_path=lambda value, base: None,
        resolve_csl=lambda value, base: None,
        style_names=lambda: (),
    )
    assert got == (None, None)


def test_citation_options_without_a_style_leave_the_engine_default(tmp_path):
    meta = {"bibliography": "r.bib"}
    assert _options(meta, None, tmp_path) == (tmp_path / "r.bib", None)


def test_citation_options_refuse_a_style_value_that_resolves_to_nothing(
    tmp_path,
):
    from epy_export._core._markdown_writers._cite_style import StyleError

    meta = {"bibliography": "r.bib", "csl": "mla"}
    with pytest.raises(StyleError, match="'mla'"):
        _options(meta, None, tmp_path)


def test_citation_options_pass_a_declared_style_by_id(tmp_path):
    meta = {"bibliography": "r.bib", "csl": "apa"}
    got = _options(meta, tmp_path / "csl_apa.csl", tmp_path)
    assert got == (tmp_path / "r.bib", "apa")


def test_citation_options_pass_a_house_style_as_a_path(tmp_path):
    meta = {"bibliography": "r.bib", "citation-style": "house.csl"}
    house = tmp_path / "house.csl"
    assert _options(meta, house, tmp_path) == (tmp_path / "r.bib", house)


# -- the one citation reading of the family (E2-37) -------------------------


def test_a_document_path_reads_against_the_document_and_needs_a_file(tmp_path):
    from epy_export._core._styles._identity_read import document_path

    refs = tmp_path / "refs.bib"
    refs.write_text("", encoding="utf-8")
    assert document_path("refs.bib", tmp_path) == refs.resolve()
    assert document_path(str(refs), None) == refs
    assert document_path("absent.bib", tmp_path) is None


def test_a_style_value_resolves_to_an_id_a_file_or_nothing(tmp_path):
    from epy_export._core._markdown_writers._cite_style import (
        StyleError,
        load_styles,
    )
    from epy_export._core._styles._identity_read import citation_style

    assert citation_style(None, None) == load_styles().default
    assert citation_style(" Modern-Language-Association ", None) == (
        "modern-language-association"
    )
    with pytest.raises(StyleError, match="'mla'.*neither a declared style id"):
        citation_style("mla", None)
    assert citation_style("nature", None) == "nature"
    named = tmp_path / "csl_apa.csl"
    named.write_text("<style/>", encoding="utf-8")
    assert citation_style("csl_apa.csl", tmp_path) == "apa"
    house = tmp_path / "house.csl"
    house.write_text("<style/>", encoding="utf-8")
    assert citation_style("house.csl", tmp_path) == house.resolve()
    with pytest.raises(StyleError, match="absent.csl"):
        citation_style("absent.csl", tmp_path)


def test_document_citations_need_a_bibliography_then_read_the_first_style_key(
    tmp_path,
):
    from epy_export._core._styles._identity_read import document_citations

    assert document_citations({}, tmp_path) == (None, None)
    assert document_citations({"bibliography": "absent.bib"}, tmp_path) == (
        None,
        None,
    )
    (tmp_path / "refs.bib").write_text("", encoding="utf-8")
    bib = (tmp_path / "refs.bib").resolve()
    meta = {"bibliography": "refs.bib", "citation-style": "apa", "csl": "ieee"}
    assert document_citations(meta, tmp_path) == (bib, "ieee")
    assert document_citations(
        meta, tmp_path, style_keys=("citation-style", "csl")
    ) == (bib, "apa")


def test_an_undeclared_style_value_is_refused_by_name_with_a_bibliography(
    tmp_path,
):
    from epy_export._core._markdown_writers._cite_style import StyleError
    from epy_export._core._styles._identity_read import document_citations

    (tmp_path / "refs.bib").write_text("", encoding="utf-8")
    meta = {"bibliography": "refs.bib", "csl": "mla"}
    with pytest.raises(StyleError, match="'mla'"):
        document_citations(meta, tmp_path)
