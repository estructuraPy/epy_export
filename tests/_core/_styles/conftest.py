"""The nine layouts, their resolved fonts and their stylesheets, once."""

from __future__ import annotations

from collections.abc import Callable, Iterator, Mapping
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


class _PerIdentity(Mapping):
    """Build one identity's entry when a test first asks for it.

    A licensed font one identity needs then only reaches the tests that use
    that identity.
    """

    def __init__(self, build: Callable[[str], Any]) -> None:
        self._build = build
        self._built: dict[str, Any] = {}

    def __getitem__(self, layout_id: str) -> Any:
        if layout_id not in self._built:
            self._built[layout_id] = self._build(layout_id)
        return self._built[layout_id]

    def __iter__(self) -> Iterator[str]:
        return iter(LAYOUT_IDS)

    def __len__(self) -> int:
        return len(LAYOUT_IDS)


@pytest.fixture(scope="session")
def fonts(layouts: Mapping[str, Mapping[str, Any]]) -> Mapping[str, Any]:
    return _PerIdentity(lambda i: resolve_style_fonts(layouts[i]))


@pytest.fixture(scope="session")
def sheets(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> Mapping[str, StyleSheet]:
    return _PerIdentity(
        lambda i: compile_style(
            layouts[i], type_scale_factor=1.0, fonts=fonts[i]
        )
    )
