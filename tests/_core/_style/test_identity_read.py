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
