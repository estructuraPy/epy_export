"""The multi-size ICO writer."""

from __future__ import annotations

from pathlib import Path
from typing import cast

import pytest
from PIL import Image

from epy_export._core._files import _icon


def _logo(path: Path, mode: str = "RGBA") -> Path:
    Image.new(mode, (40, 20), (200, 30, 30, 255)[: len(mode)]).save(path)
    return path


def test_a_wide_logo_is_centred_on_a_square_canvas() -> None:
    src = Image.new("RGBA", (40, 20), (200, 30, 30, 255))
    canvas = _icon.letterbox(src, 16)
    assert canvas.size == (16, 16)
    pixel = cast(tuple[int, ...], canvas.getpixel((8, 8)))
    border = cast(tuple[int, ...], canvas.getpixel((8, 0)))
    assert pixel[3] == 255
    assert border[3] == 0


def test_an_opaque_logo_is_letterboxed_without_a_mask() -> None:
    src = Image.new("RGB", (40, 20), (200, 30, 30))
    assert _icon.letterbox(src, 16).size == (16, 16)


def test_the_ico_records_one_frame_per_size(tmp_path: Path) -> None:
    ico = tmp_path / "out" / "logo.ico"
    count = _icon.generate(_logo(tmp_path / "logo.png"), ico)
    assert count == len(_icon.SIZES)
    assert _icon.verify_ico(ico) == len(_icon.SIZES)
    assert ico.stat().st_size > 0


def test_a_missing_source_is_named(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="Source image not found"):
        _icon.generate(tmp_path / "none.png", tmp_path / "x.ico")


def test_a_short_ico_is_refused(tmp_path: Path, monkeypatch) -> None:
    monkeypatch.setattr(_icon, "verify_ico", lambda path: 1)
    with pytest.raises(ValueError, match="size count mismatch"):
        _icon.generate(_logo(tmp_path / "logo.png"), tmp_path / "x.ico")
