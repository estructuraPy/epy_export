"""One identity read through the owner's door."""

from __future__ import annotations

from dataclasses import dataclass
from types import SimpleNamespace
from typing import Any

from epy_export._core._style._identity_read import read_identity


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


def test_citation_options_pass_a_declared_style_by_id(tmp_path):
    meta = {"bibliography": "r.bib", "csl": "apa"}
    got = _options(meta, tmp_path / "csl_apa.csl", tmp_path)
    assert got == (tmp_path / "r.bib", "apa")


def test_citation_options_pass_a_house_style_as_a_path(tmp_path):
    meta = {"bibliography": "r.bib", "citation-style": "house.csl"}
    house = tmp_path / "house.csl"
    assert _options(meta, house, tmp_path) == (tmp_path / "r.bib", house)
