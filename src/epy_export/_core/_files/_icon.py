"""Turn an application's logo PNG into a multi-size Windows ICO.

Pillow is imported lazily so that importing this module never requires it;
only the build script that draws an icon does.
"""

from __future__ import annotations

import io
import struct
from pathlib import Path
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from PIL import Image

__all__ = ["SIZES", "generate", "letterbox", "verify_ico", "write_ico"]

SIZES = [16, 32, 48, 256]
"""The frame sizes of the ICO, in pixels."""


def letterbox(src: Image.Image, size: int) -> Image.Image:
    """Return a square RGBA canvas with the source image letterboxed.

    The canvas is ``size`` x ``size`` pixels (transparent background).
    The source is scaled to fit, preserving aspect ratio, and centered.
    """
    from PIL import Image  # noqa: PLC0415

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    thumb = src.copy()
    thumb.thumbnail((size, size), Image.Resampling.LANCZOS)
    x = (size - thumb.width) // 2
    y = (size - thumb.height) // 2
    canvas.paste(thumb, (x, y), mask=thumb if thumb.mode == "RGBA" else None)
    return canvas


def write_ico(frames: list[Image.Image], ico_path: Path) -> None:
    """Write a multi-size ICO file using PNG-compressed entries.

    PNG-compressed ICO entries are valid from Windows Vista onward.
    The binary layout is:
        6-byte ICONDIR header
        N * 16-byte ICONDIRENTRY records
        N PNG blobs
    """
    png_blobs: list[bytes] = []
    for frame in frames:
        buf = io.BytesIO()
        frame.convert("RGBA").save(buf, format="PNG")
        png_blobs.append(buf.getvalue())

    n = len(png_blobs)
    header = struct.pack("<HHH", 0, 1, n)  # reserved=0, type=1(ICO), count
    entries = b""
    image_data = b""
    cur_offset = 6 + n * 16

    for size, blob in zip(SIZES, png_blobs, strict=True):
        edge = 0 if size == 256 else size  # 0 encodes 256 in ICONDIRENTRY
        entries += struct.pack(
            "<BBBBHHII",
            edge,  # width (0 means 256)
            edge,  # height (0 means 256)
            0,  # color count (0 = no palette)
            0,  # reserved
            1,  # color planes
            32,  # bits per pixel
            len(blob),  # size of image data in bytes
            cur_offset,  # offset of image data from start of file
        )
        image_data += blob
        cur_offset += len(blob)

    ico_path.write_bytes(header + entries + image_data)


def verify_ico(ico_path: Path) -> int:
    """Parse the ICO header and return the number of sizes recorded."""
    with ico_path.open("rb") as fh:
        _reserved, _type, count = struct.unpack("<HHH", fh.read(6))
    return count


def generate(source_png: Path, ico_path: Path) -> int:
    """Load ``source_png`` and write a multi-size ICO at ``ico_path``.

    Returns:
        The number of frames recorded in the written ICO.

    Raises:
        FileNotFoundError: ``source_png`` does not exist.
        ValueError: The written ICO does not hold one frame per size.
    """
    from PIL import Image  # noqa: PLC0415

    if not source_png.exists():
        raise FileNotFoundError(f"Source image not found: {source_png}")
    ico_path.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(source_png) as opened:
        src = opened.convert("RGBA")
    write_ico([letterbox(src, s) for s in SIZES], ico_path)
    count = verify_ico(ico_path)
    if count != len(SIZES):
        raise ValueError(
            f"ICO size count mismatch: expected {len(SIZES)}, got {count}"
        )
    return count
