"""The one reader of the shipped ``_config`` data.

``_config`` is user-editable and auto-detected: the files are discovered, a
user overlay may edit or add an entry, and removing one entry makes only that
entry unavailable, refused here by name. The single ``.epyson`` reader and the
overlay come from epy_kepygit; this module only names where epy_export's own
configuration lives.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from epy_kepygit.epy_suite_connect import ConfigStore, read_epyson

__all__ = ["CONFIG", "SETTINGS", "STORE", "read_config", "read_setting"]

CONFIG = Path(__file__).resolve().parents[2] / "_config"
SETTINGS = CONFIG / "_settings"
STORE = ConfigStore("epy_export", CONFIG)


def read_config(folder: str, stem: str) -> dict[str, Any]:
    """Return one ``_config/<folder>/<stem>.epyson`` entry with the overlay.

    Raises:
        FileNotFoundError: Naming the entry, when it is absent or removed.
        ValueError: The entry is not a JSON object.
    """
    path = CONFIG / folder / f"{stem}.epyson"
    found = STORE.file(path)
    if not found.is_file():
        raise FileNotFoundError(
            f"configuration entry {folder}/{stem} is not available "
            f"(no {path.name} in the shipped config or the user overlay)"
        )
    if found != path:
        return read_epyson(found)
    data = STORE.read_file(path)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: a configuration entry is a JSON object")
    return data


def read_setting(stem: str) -> dict[str, Any]:
    """Return one ``_config/_settings`` entry, read by name."""
    return read_config("_settings", stem)
