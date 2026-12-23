"""The design-block and disclosure insert actions."""

from __future__ import annotations

import pytest

from epy_export._core._styles._design import BASE_BLOCKS, DesignBlockError
from epy_export._ui.design_insert import DesignInsertMixin


class _Editor(DesignInsertMixin):
    DESIGN_KINDS = BASE_BLOCKS

    def __init__(self) -> None:
        self.inserted: list[tuple[str, str]] = []

    def _insert_template(self, skeleton: str, token: str) -> None:
        self.inserted.append((skeleton, token))


def test_a_design_block_is_inserted_with_its_selection_token() -> None:
    editor = _Editor()

    editor.insert_design_block()
    editor.insert_design_block("card")

    assert "{.stat}" in editor.inserted[0][0]
    assert editor.inserted[0][1] == "42"
    assert editor.inserted[1][1] == "Card title"


def test_a_block_the_editor_does_not_publish_is_refused() -> None:
    with pytest.raises(DesignBlockError, match="verdict"):
        _Editor().insert_design_block("verdict")


def test_a_disclosure_is_inserted_as_a_fenced_note() -> None:
    editor = _Editor()

    editor.insert_disclosure()

    skeleton, token = editor.inserted[0]
    assert "{.disclosure}" in skeleton
    assert token in skeleton
    with pytest.raises(DesignBlockError, match="nope"):
        editor.insert_disclosure("nope")
