"""Read one identity (layout and resolved fonts) through the owner's door.

Reports, slides and papers each load the backend door of ``epy_docs`` their
own way (and name its absence their own way), then read an identity from
it identically. The read lives here once; the caller supplies the two
result types, which are its own.
"""

from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any, TypeVar

__all__ = ["docs_asset", "read_identity"]

_Identity = TypeVar("_Identity")
_Fonts = TypeVar("_Fonts")


def read_identity(
    door: Any,
    layout_id: str,
    identity_type: Callable[..., _Identity],
    fonts_type: Callable[..., _Fonts],
) -> _Identity:
    """Read one identity from the identity door of ``epy_docs``.

    Args:
        door: The loaded door (``load_layout`` and ``resolve_fonts``).
        layout_id: The identity id.
        identity_type: Called with ``layout_id``, ``layout`` and ``fonts``
            keywords; the caller's identity record.
        fonts_type: Called with ``family`` and ``faces`` keywords once per
            font role; the caller's font-files record.

    Returns:
        The identity, with every font role resolved to catalogue files.
    """
    layout = door.load_layout(layout_id)
    resolved = door.resolve_fonts(layout)
    fonts = {
        role: fonts_type(family=font.family, faces=dict(font.faces))
        for role, font in resolved.roles.items()
    }
    return identity_type(layout_id=layout_id, layout=layout, fonts=fonts)


def docs_asset(door: Any, asset_id: str) -> Path:
    """Return one bundled asset of ``epy_docs``, resolved and hash-verified.

    ``epy_docs`` owns the citation styles (``csl_*``) and the Word reference
    documents (``docx_*``); the family keeps no copy and asks by id.

    Args:
        door: The loaded door (``resolve_asset``).
        asset_id: An id of the owner's asset catalogue, e.g. ``csl_ieee``.

    Returns:
        The absolute path of the file.
    """
    return Path(door.resolve_asset(asset_id))
