"""One ``@font-face`` per catalog style, from files the catalog vouches for."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import Any

import pytest

from epy_export._core import _backends
from epy_export._core._style import _fonts
from epy_export._core._style._door import door

from ._support import LAYOUT_IDS, parse_css

STYLES = {"regular", "bold", "italic", "bold_italic"}


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_each_asset_gets_one_face_per_style_and_one_math_face(
    layout_id: str, fonts: Mapping[str, Any]
) -> None:
    resolved = fonts[layout_id]

    faces = _fonts.font_faces(resolved)

    assets = {f.asset_id for f in faces}
    expected = {r.asset_id for r in resolved.roles.values()}
    if resolved.companion is not None:
        expected.add(resolved.companion.asset_id)
    assert assets == expected
    for asset in assets:
        styles = [f.style for f in faces if f.asset_id == asset]
        assert len(styles) == len(set(styles))
        wanted = {"math"} if "math" in styles else STYLES
        assert set(styles) == wanted


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_each_face_names_an_existing_catalog_file(
    layout_id: str, fonts: Mapping[str, Any]
) -> None:
    for face in _fonts.font_faces(fonts[layout_id]):
        assert face.path.is_file()
        assert (face.weight, face.slant) == _fonts.FACE_STYLES[face.style]


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_css_of_a_face_is_a_file_url_with_weight_and_style(
    layout_id: str, fonts: Mapping[str, Any]
) -> None:
    for face in _fonts.font_faces(fonts[layout_id]):
        ((selector, declarations),) = parse_css(_fonts.font_face_css(face))

        assert selector == "@font-face"
        assert declarations["font-family"] == f'"{face.family}"'
        assert declarations["font-weight"] == str(face.weight)
        assert declarations["font-style"] == face.slant
        url = re.fullmatch(
            r'url\("(.+)"\) format\("(\w+)"\)', declarations["src"]
        )
        assert url is not None
        assert url.group(1) == face.path.resolve().as_uri()
        assert url.group(1).startswith("file:///")
        assert (
            url.group(2)
            == {".otf": "opentype", ".ttf": "truetype"}[
                face.path.suffix.lower()
            ]
        )


def test_a_style_the_asset_does_not_publish_reuses_the_regular_file(
    fonts: Mapping[str, Any],
) -> None:
    faces = [
        f
        for f in _fonts.font_faces(fonts["handwritten"])
        if f.asset_id == _fonts.font_faces(fonts["handwritten"])[0].asset_id
    ]
    by_style = {f.style: f for f in faces}

    assert {f.style for f in faces if f.reused} == {
        "bold",
        "italic",
        "bold_italic",
    }
    assert not by_style["regular"].reused
    assert {f.path for f in faces} == {by_style["regular"].path}


def test_a_file_without_a_css_format_is_refused(
    fonts: Mapping[str, Any],
) -> None:
    face = replace(
        _fonts.font_faces(fonts["minimal"])[0], path=Path("font.woff9")
    )

    with pytest.raises(door().AssetError, match="no known CSS font format"):
        _fonts.font_face_css(face)


def test_the_resolved_fonts_of_a_style_come_from_the_door(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    resolved = _fonts.resolve_style_fonts(layouts["minimal"])

    assert resolved.layout_id == "minimal"
    assert resolved.roles["body"].asset_id == "font_tex_gyre_heros"


@pytest.mark.parametrize(
    ("layout_id", "style", "tag", "present"),
    [
        ("academic", "regular", "smcp", True),
        ("academic", "regular", "zzzz", False),
        ("corporate", "regular", "smcp", False),
    ],
)
def test_a_font_feature_is_read_from_the_gsub_table(
    layout_id: str,
    style: str,
    tag: str,
    present: bool,
    fonts: Mapping[str, Any],
) -> None:
    path = fonts[layout_id].roles["heading"].faces[style]

    assert _fonts.font_has_feature(path, tag) is present


def test_reading_features_without_fonttools_names_what_is_missing(
    monkeypatch: pytest.MonkeyPatch, fonts: Mapping[str, Any]
) -> None:
    path = fonts["minimal"].roles["body"].faces["regular"]
    _fonts.font_has_feature.cache_clear()
    monkeypatch.setattr(
        _fonts,
        "load_backend",
        lambda name, *, why: (_ for _ in ()).throw(
            _backends.BackendUnavailableError(f"{name}: {why}")
        ),
    )

    with pytest.raises(_backends.BackendUnavailableError, match="fontTools"):
        _fonts.font_has_feature(path, "smcp")
    _fonts.font_has_feature.cache_clear()
