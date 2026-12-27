"""Versioning and line diffs for an application's kepy store.

The studio-facing surface of ``epy_kepygit``: any SQLite store (a
``.kepy`` or a ``.db``) is versioned the same way, so every viewer reads
the same contract. One copy here replaces the identical ``versions.py``
each application carried under its own door.
"""

from __future__ import annotations

from pathlib import Path
from typing import Any

from epy_export._core._backends import load_backend

__all__ = ["content", "diff", "restore", "version_diff", "versions"]

BACKEND = "epy_kepygit"

#: A document path that starts with ``<library>/`` of the suite is
#: namespaced: only its owner writes there.
NAMESPACE_PREFIX = "epy_"


def _store(db_path: str | Path) -> Any:
    kepygit = load_backend(BACKEND, why="version a kepy store")
    return kepygit.KepyGit(db_path)


def versions(db_path: str | Path, path: str) -> list[dict[str, object]]:
    """Return the version history of one document."""
    with _store(db_path) as git:
        return [
            {
                "version": item.version,
                "sha256": item.sha256,
                "created_at": item.created_at,
                "changed": item.changed,
            }
            for item in git.versions(path)
        ]


def content(db_path: str | Path, path: str, version: int) -> str:
    """Return the full text of one version."""
    with _store(db_path) as git:
        return git.content(path, version)


def diff(db_path: str | Path, path: str, before: int, after: int) -> str:
    """Return the git-style line diff between two versions."""
    with _store(db_path) as git:
        return git.diff(path, before, after)


def restore(
    db_path: str | Path, path: str, version: int, *, author: str
) -> int:
    """Append a version with an older version's text; return its number.

    ``author`` is the user's declared identity; there is no default. A
    document in a library namespace is restored through that library's
    door of the store.

    Raises:
        ValueError: When ``author`` is blank.
    """
    if not author.strip():
        raise ValueError(
            "restoring a version needs the author: declare the user's "
            "identity first"
        )
    kepygit = load_backend(BACKEND, why="version a kepy store")
    library, separator, name = path.partition("/")
    if separator and library.startswith(NAMESPACE_PREFIX):
        with kepygit.ProjectStore(
            db_path, library=library, author=author
        ) as store:
            return store.restore(name, version).version
    with _store(db_path) as git:
        return git.restore(path, version, author=author).version


def version_diff(db_path: str | Path, path: str, version: int) -> str:
    """Return the stored diff of one version against its parent."""
    with _store(db_path) as git:
        return git.version_diff(path, version)
