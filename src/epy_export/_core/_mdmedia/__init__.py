"""Where the image of a Markdown ``![alt](src)`` comes from.

The Word and PowerPoint writers read the same three kinds of source: a
``data:`` URI, a file next to the document and a remote URL. One reader
keeps them identical.
"""

from __future__ import annotations

import base64
import io
import re
from pathlib import Path
from urllib.parse import unquote

from markdown_it.token import Token

__all__ = ["image_alt", "image_source"]

_REMOTE = re.compile(r"^[a-z][a-z0-9+.-]*://")


def image_alt(token: Token) -> str:
    """Return the alternative text of an image token."""
    return "".join(child.content for child in token.children or [])


def image_source(src: str, base_dir: Path | None) -> io.BytesIO | str | None:
    """Resolve an image source to something a writer can embed.

    Args:
        src: The (possibly percent-encoded) ``src`` of the image.
        base_dir: Where relative paths resolve, or ``None``.

    Returns:
        The decoded bytes of a ``data:`` URI, the path of an existing file
        as text, or ``None`` when the image is remote, missing or empty.
    """
    src = unquote(src)
    if src.startswith("data:") and ";base64," in src:
        return io.BytesIO(base64.b64decode(src.split(",", 1)[1]))
    if src and not _REMOTE.match(src):
        path = Path(src)
        if not path.is_absolute() and base_dir is not None:
            path = base_dir / path
        if path.is_file():
            return str(path)
    return None
