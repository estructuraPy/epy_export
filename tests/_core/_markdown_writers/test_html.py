"""Tests for ``epy_export._core._markdown_writers._html``."""

from __future__ import annotations

from pathlib import Path

from epy_export._core._markdown_writers._html import base_href


def test_base_href_names_the_directory_with_a_trailing_slash(tmp_path):
    tag = base_href(tmp_path)
    assert tag.startswith('<base href="file:///')
    assert tag.endswith('/">')


def test_base_href_of_a_root_directory_is_not_given_a_second_slash(tmp_path):
    root = Path(tmp_path.anchor)
    assert base_href(root).endswith('/">')
    assert '//"' not in base_href(root)


def test_base_href_without_a_directory_is_empty():
    assert base_href(None) == ""
