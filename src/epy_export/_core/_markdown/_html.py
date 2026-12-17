"""Small HTML head helpers shared by the document renderers."""

from __future__ import annotations

from pathlib import Path

__all__ = ["base_href"]


def base_href(base_dir: Path | None) -> str:
    """Build a ``<base>`` tag so relative images and links resolve.

    Args:
        base_dir: Directory relative references resolve against, or
            ``None`` for a document with no home directory.

    Returns:
        The tag, or an empty string when ``base_dir`` is ``None``.
    """
    if base_dir is None:
        return ""
    uri = base_dir.resolve().as_uri()
    if not uri.endswith("/"):
        uri += "/"
    return f'<base href="{uri}">'
