"""The custom themes one application keeps in its own folder.

Reports and papers each carried the same code to read
the themes saved from the theme editor, to write one (staged beside its
final name and read back through the export door first, so a payload the
door refuses leaves nothing) and to delete one. It is written once here;
an application states its folder name and where its identities and its
theme files come from. Nothing here imports Qt at module level.
"""

from __future__ import annotations

import os
import re
import sys
from collections.abc import Callable, Collection, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any, TypeVar

from epy_export._core._files._theme_files import (
    list_user_theme_files,
    write_user_theme_json,
)
from epy_export._ui._theme import read_theme_file
from epy_export._ui._theme_style import ThemeError, UserTheme

__all__ = [
    "UserThemeCatalogue",
    "config_root",
    "merge_user_themes",
    "safe_stem",
]

_Built = TypeVar("_Built")

_SAFE_STEM_RE = re.compile(r"[^A-Za-z0-9_-]+")


def safe_stem(name: str) -> str:
    """Slugify a theme name into a safe ``.epyson`` file stem."""
    slug = _SAFE_STEM_RE.sub("-", name.strip().lower()).strip("-")
    return slug or "custom-theme"


def _fallback_config_root() -> str:
    """Qt-free approximation of ``QStandardPaths.AppConfigLocation``."""
    if sys.platform == "win32":
        return os.environ.get("APPDATA") or str(
            Path.home() / "AppData" / "Roaming"
        )
    if sys.platform == "darwin":
        return str(Path.home() / "Library" / "Application Support")
    return os.environ.get("XDG_CONFIG_HOME") or str(Path.home() / ".config")


def config_root() -> Path:
    """Return the per-user configuration root of the running application.

    ``QStandardPaths.AppConfigLocation`` when Qt can be imported; when it
    cannot (a headless render, or Qt broken on this machine) the same
    place from the operating system's own convention, so a theme saved
    under a real Qt session is still found once Qt is available again.
    """
    try:
        from PySide6.QtCore import QStandardPaths  # noqa: PLC0415

        root = QStandardPaths.writableLocation(
            QStandardPaths.StandardLocation.AppConfigLocation
        )
    except ImportError:
        root = _fallback_config_root()
    return Path(root)


@dataclass(frozen=True)
class UserThemeCatalogue:
    """One application's folder of custom themes.

    Attributes:
        app_name: The folder under the configuration root that holds them
            (``<root>/<app_name>/themes``).
        layouts: Returns the identity ids ePy Docs publishes; a custom
            theme must carry one, and may not take one's id.
    """

    app_name: str
    layouts: Callable[[], Collection[str]]

    def directory(self) -> Path:
        """Return the writable folder that holds the custom themes."""
        return config_root() / self.app_name / "themes"

    def read_all(self, directory: Path) -> dict[str, UserTheme]:
        """Return every readable stored custom theme of ``directory``.

        A file the export door refuses is skipped: one corrupt theme among
        many must not hide the rest. So is a theme whose identity ePy Docs
        does not publish: there is nothing to build it on.
        """
        published = self.layouts()
        stored: dict[str, UserTheme] = {}
        for path in list_user_theme_files(directory):
            if path.name.endswith(".new.epyson"):
                continue
            try:
                user = read_theme_file(path)
            except ThemeError:
                continue
            if user.document_layout in published:
                stored[user.id] = user
        return stored

    def save(
        self,
        directory: Path,
        name: str,
        colors: dict[str, str],
        *,
        theme_id: str | None,
        document_layout: str,
        typography: dict[str, Any] | None,
        callouts: dict[str, dict[str, str]] | None,
    ) -> str:
        """Persist one custom theme into ``directory`` and return its id.

        The file is written beside its final name and read back through
        the export door first, so a payload the door refuses leaves
        nothing.

        Args:
            directory: The folder (see :meth:`directory`).
            name: The display name.
            colors: The eight palette colours.
            theme_id: The id to overwrite; derived from ``name`` when
                ``None``.
            document_layout: The identity the theme carries.
            typography: The optional typography block.
            callouts: The optional callouts block.

        Raises:
            ThemeError: Naming what is wrong, when the name is empty, the
                id is an identity of ePy Docs, or the door refuses a value.
            OSError: When the folder cannot be written.
        """
        clean = name.strip()
        if not clean:
            raise ThemeError("a theme needs a display name")
        chosen = safe_stem(theme_id or clean)
        if chosen in self.layouts():
            raise ThemeError(f"{chosen!r} is an identity of ePy Docs")
        payload: dict[str, Any] = {
            "id": chosen,
            "display_name": clean,
            "palette": colors,
            "document_layout": document_layout,
        }
        if typography is not None:
            payload["typography"] = typography
        if callouts is not None:
            payload["callouts"] = callouts
        directory.mkdir(parents=True, exist_ok=True)
        target = directory / f"{chosen}.epyson"
        staged = directory / f"{chosen}.new.epyson"
        write_user_theme_json(staged, payload)
        try:
            read_theme_file(staged)
        except ThemeError:
            staged.unlink(missing_ok=True)
            raise
        staged.replace(target)
        return chosen

    def delete(self, directory: Path, theme_id: str) -> None:
        """Delete a custom theme by id (no-op if it does not exist)."""
        (directory / f"{theme_id}.epyson").unlink(missing_ok=True)


def merge_user_themes(
    identities: Mapping[str, _Built],
    users: Mapping[str, UserTheme],
    build: Callable[[UserTheme, _Built], _Built],
) -> dict[str, _Built]:
    """Return the identities plus each user theme built on its identity.

    Args:
        identities: The application's themes, by identity id.
        users: The stored custom themes, by id.
        build: Builds the theme of one stored custom theme from the theme
            of the identity it carries.

    Returns:
        The identities, then the custom themes (a custom theme carries an
        identity the application publishes, so it never replaces one).
    """
    merged = dict(identities)
    for user in users.values():
        merged[user.id] = build(user, merged[user.document_layout])
    return merged
