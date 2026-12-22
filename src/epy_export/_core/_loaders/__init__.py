"""The one reader of the shipped ``_config`` data.

``_config`` is user-editable and auto-detected: the files are discovered, a
user overlay may edit or add an entry, and removing one entry makes only that
entry unavailable, refused here by name. The single ``.epyson`` reader and the
overlay come from epy_kepygit; this module only names where epy_export's own
configuration lives. epy_kepygit is reached inside the functions, never at
import time: the facade loads with no sibling installed.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from typing import Any

__all__ = ["CONFIG", "SETTINGS", "read_config", "read_setting", "store"]

CONFIG = Path(__file__).resolve().parents[2] / "_config"
SETTINGS = CONFIG / "_settings"


@lru_cache(maxsize=1)
def store() -> Any:
    """Return the overlaid view of epy_export's ``_config``."""
    from epy_kepygit.epy_suite_connect import ConfigStore  # noqa: PLC0415

    return ConfigStore("epy_export", CONFIG)


def read_config(folder: str, stem: str) -> dict[str, Any]:
    """Return one ``_config/<folder>/<stem>.epyson`` entry with the overlay.

    Raises:
        FileNotFoundError: Naming the entry, when it is absent or removed.
        ValueError: The entry is not a JSON object.
    """
    from epy_kepygit.epy_suite_connect import read_epyson  # noqa: PLC0415

    path = CONFIG / folder / f"{stem}.epyson"
    found = store().file(path)
    if not found.is_file():
        raise FileNotFoundError(
            f"configuration entry {folder}/{stem} is not available "
            f"(no {path.name} in the shipped config or the user overlay)"
        )
    if found != path:
        return read_epyson(found)
    data = store().read_file(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a configuration entry is a JSON object")
    return data


def read_setting(stem: str) -> dict[str, Any]:
    """Return one ``_config/_settings`` entry, read by name."""
    return read_config("_settings", stem)
