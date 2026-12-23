"""The nine layouts, their resolved fonts and their stylesheets, once."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import pytest

from epy_export._core._styles import (
    StyleSheet,
    compile_style,
    resolve_style_fonts,
)
from epy_export._core._styles._door import load_layout

from ._support import LAYOUT_IDS


@pytest.fixture(scope="session")
def layouts() -> Mapping[str, Mapping[str, Any]]:
    return {layout_id: load_layout(layout_id) for layout_id in LAYOUT_IDS}


@pytest.fixture(scope="session")
def fonts(layouts: Mapping[str, Mapping[str, Any]]) -> Mapping[str, Any]:
    return {i: resolve_style_fonts(layout) for i, layout in layouts.items()}


@pytest.fixture(scope="session")
def sheets(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> Mapping[str, StyleSheet]:
    return {
        i: compile_style(layout, type_scale_factor=1.0, fonts=fonts[i])
        for i, layout in layouts.items()
    }
