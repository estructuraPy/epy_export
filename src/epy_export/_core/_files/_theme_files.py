"""Reading and writing the user-saved theme ``.epyson`` files.

epy_reports, epy_slides and epy_papers each carried the same writer
(leaf objects on one line) and the same directory lister. The bundled
identities are not read here: ePy Docs owns them.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

__all__ = ["list_user_theme_files", "write_user_theme_json"]


def write_user_theme_json(path: Path, payload: dict[str, Any]) -> None:
    """Serialize ``payload`` as JSON, leaf objects inline, to ``path``."""
    from epy_kepygit.epy_suite_connect import write_epyson  # noqa: PLC0415

    write_epyson(path, payload)


def list_user_theme_files(directory: Path) -> list[Path]:
    """Return user theme ``.epyson`` file paths under ``directory``.

    Returns an empty list (not an error) when ``directory`` does not
    exist yet: "no user themes saved" is a genuinely optional state,
    unlike a missing bundled asset.
    """
    if not directory.is_dir():
        return []
    return sorted(directory.glob("*.epyson"))
