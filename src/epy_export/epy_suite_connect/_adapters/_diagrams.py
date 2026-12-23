"""Bind this engine's diagram blocks to the one owner, ``epy_docs``.

The vocabulary (kinds, source syntax, es/en names, identity theme, the
vendored offline asset) is published on ``epy_docs.epy_suite_connect``.
This adapter only checks that every name the engine needs is there and
hands the module back as the :class:`DiagramOwner`. A missing name is a
loud refusal naming it: there is no second vocabulary and no fallback.
"""

from __future__ import annotations

import importlib
from typing import cast

from ..._core._markdown_writers._diagrams import (
    DiagramError,
    DiagramImageOwner,
    DiagramOwner,
)

__all__ = [
    "IMAGE_NAMES",
    "OWNER_MODULE",
    "REQUIRED_NAMES",
    "diagram_image_owner",
    "diagram_owner",
]

OWNER_MODULE = "epy_docs.epy_suite_connect"
REQUIRED_NAMES = (
    "diagram_kinds",
    "diagram_kind_name",
    "diagram_sample",
    "diagram_kind_of",
    "diagram_validate",
    "diagram_html",
)
IMAGE_NAMES = (*REQUIRED_NAMES, "diagram_write")


def _bind(names: tuple[str, ...]) -> object:
    """Import the owner and check it publishes every name in ``names``."""
    try:
        owner = importlib.import_module(OWNER_MODULE)
    except ImportError as error:
        raise DiagramError(
            f"epy_docs diagram renderer not installed: {OWNER_MODULE} "
            f"cannot be imported ({error}); install the epy_export[docs] extra"
        ) from error
    missing = [name for name in names if not hasattr(owner, name)]
    if missing:
        raise DiagramError(
            f"{OWNER_MODULE} does not publish {missing} yet; the diagram "
            "vocabulary has one owner and this engine carries no copy"
        )
    return owner


def diagram_owner() -> DiagramOwner:
    """Return the owner of the diagram vocabulary.

    Raises:
        DiagramError: Naming the owner module when it cannot be imported,
            or the names it does not publish yet.
    """
    # The names were verified present above; a module cannot be typed.
    return cast("DiagramOwner", _bind(REQUIRED_NAMES))


def diagram_image_owner() -> DiagramImageOwner:
    """Return the owner, checked to also draw diagrams into image files.

    Raises:
        DiagramError: Naming the owner module when it cannot be imported,
            or the names (``diagram_write`` among them) it does not publish.
    """
    return cast("DiagramImageOwner", _bind(IMAGE_NAMES))
