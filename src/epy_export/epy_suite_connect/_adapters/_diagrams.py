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

from ..._core._markdown._diagrams import DiagramError, DiagramOwner

__all__ = ["OWNER_MODULE", "REQUIRED_NAMES", "diagram_owner"]

OWNER_MODULE = "epy_docs.epy_suite_connect"
REQUIRED_NAMES = (
    "diagram_kinds",
    "diagram_kind_name",
    "diagram_sample",
    "diagram_validate",
    "diagram_html",
)


def diagram_owner() -> DiagramOwner:
    """Return the owner of the diagram vocabulary.

    Raises:
        DiagramError: Naming the owner module when it cannot be imported,
            or the names it does not publish yet.
    """
    try:
        owner = importlib.import_module(OWNER_MODULE)
    except ImportError as error:
        raise DiagramError(
            f"the diagram owner {OWNER_MODULE} cannot be imported: {error}"
        ) from error
    missing = [name for name in REQUIRED_NAMES if not hasattr(owner, name)]
    if missing:
        raise DiagramError(
            f"{OWNER_MODULE} does not publish {missing} yet; the diagram "
            "vocabulary has one owner and this engine carries no copy"
        )
    # The names were verified present above; a module cannot be typed.
    return cast("DiagramOwner", owner)
