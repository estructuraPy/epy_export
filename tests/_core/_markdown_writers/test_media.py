"""Where an image of a Markdown document comes from."""

from __future__ import annotations

import base64
from pathlib import Path

from markdown_it.token import Token

from epy_export._core._markdown_writers._media import image_alt, image_source


def test_alt_is_the_text_of_the_children() -> None:
    token = Token("image", "img", 0)
    first, second = Token("text", "", 0), Token("code_inline", "", 0)
    first.content, second.content = "a ", "b"
    token.children = [first, second]
    assert image_alt(token) == "a b"
    assert image_alt(Token("image", "img", 0)) == ""


def test_a_data_uri_is_decoded() -> None:
    data = base64.b64encode(b"bytes").decode("ascii")
    source = image_source(f"data:image/png;base64,{data}", None)
    assert source is not None
    assert not isinstance(source, str)
    assert source.read() == b"bytes"


def test_a_relative_file_resolves_against_the_base_dir(
    tmp_path: Path,
) -> None:
    (tmp_path / "a b.png").write_bytes(b"x")
    assert image_source("a%20b.png", tmp_path) == str(tmp_path / "a b.png")


def test_an_absolute_file_needs_no_base_dir(tmp_path: Path) -> None:
    path = tmp_path / "a.png"
    path.write_bytes(b"x")
    assert image_source(str(path), None) == str(path)


def test_missing_remote_and_empty_sources_are_none(tmp_path: Path) -> None:
    assert image_source("gone.png", tmp_path) is None
    assert image_source("https://example.org/a.png", tmp_path) is None
    assert image_source("", tmp_path) is None
    assert image_source("rel.png", None) is None
