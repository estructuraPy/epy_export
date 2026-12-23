"""Picking a theme out of an application's catalogue, once."""

from __future__ import annotations

from collections.abc import Mapping
from typing import TypeVar

__all__ = ["pick"]

T = TypeVar("T")


def pick(
    catalogue: Mapping[str, T], requested: str | None, default: str
) -> T | None:
    """Return the entry for ``requested``, else for ``default``, else any.

    The order is: the requested id, the default id, the first entry of the
    catalogue. ``None`` means the catalogue is empty; what that means is
    the caller's to say (raise, or boot without colours).
    """
    if requested and requested in catalogue:
        return catalogue[requested]
    if default in catalogue:
        return catalogue[default]
    return next(iter(catalogue.values()), None)
