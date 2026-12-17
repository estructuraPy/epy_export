"""Read one identity (layout and resolved fonts) through the owner's door.

Reports, slides and papers each load the backend door of ``epy_docs`` their
own way (and name its absence their own way), then read an identity from
it identically. The read lives here once; the caller supplies the two
result types, which are its own.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping
from pathlib import Path
from typing import Any, TypeVar

__all__ = ["citation_options", "docs_asset", "read_identity"]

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


def citation_options(
    metadata: Mapping[str, str],
    base_dir: Path | None,
    *,
    style_keys: tuple[str, ...],
    resolve_doc_path: Callable[[str, Path | None], Path | None],
    resolve_csl: Callable[[str | None, Path | None], Path | None],
    style_names: Callable[[], tuple[str, ...]],
) -> tuple[Path | None, str | Path | None]:
    """Resolve the ``bibliography`` and style front matter of a document.

    A ``bibliography`` that resolves on disk enables citations; the style
    is optional. A style the owner declares is passed to the engine by its
    id; any other ``.csl`` file is passed as a path, and the engine reads
    the citation family it declares. A style that resolves to nothing
    selects the engine's default.

    Args:
        metadata: The document front matter.
        base_dir: The directory relative paths are read against.
        style_keys: The front-matter keys that name the style, in order.
        resolve_doc_path: Resolves a document-relative path to a file.
        resolve_csl: Resolves a style value to a ``.csl`` file.
        style_names: The declared style ids.

    Returns:
        ``(bibliography file or None, style id / .csl path or None)``.
    """
    bib_value = metadata.get("bibliography")
    if not bib_value:
        return None, None
    bib_path = resolve_doc_path(bib_value, base_dir)
    if bib_path is None:
        return None, None
    value = next((metadata[k] for k in style_keys if metadata.get(k)), None)
    csl_path = resolve_csl(value, base_dir)
    if csl_path is None:
        return bib_path, None
    style_id = csl_path.stem.removeprefix("csl_").replace("_", "-")
    if style_id in style_names():
        return bib_path, style_id
    return bib_path, csl_path
