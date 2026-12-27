"""The one-project ``.zepy``: the ``.kepy`` store plus its deliverables.

One project is ONE ``.kepy`` and ONE ``.zepy``. Each library writes its
own section of the ``.kepy`` through ``epy_kepygit``; this module seals
the store itself, as a consistent copy of the database, together with the
rendered deliverables its sections reference, and reads it back. Every
table travels: document histories, binary assets and the project state.

A package narrowed to some sections carries only their histories and the
assets they name; everything else is removed from the copy and the free
pages are compacted away.

A section is a document of the store. When its latest version is JSON,
the values under the keys declared in ``_config/_settings/
project_package`` (``reference_keys``) are paths of deliverables,
relative to the ``assets_root`` the caller names. Nothing is defaulted:
a missing path, a missing deliverable, an escaping path and an unknown
section are each refused by name.
"""

from __future__ import annotations

import json
import sqlite3
import tempfile
import zipfile
from contextlib import closing
from pathlib import Path
from typing import Any, cast

from epy_export import zepy
from epy_export._core._backends import load_backend
from epy_export._core._loaders import read_setting

__all__ = [
    "PackageError",
    "package_project",
    "read_project_package",
    "restore_project_package",
    "schema_version",
]

BACKEND = "epy_kepygit"

#: The tables of a store that hold section histories and their assets.
SECTION_TABLES = ("kepy_versions", "kepy_blobs", "kepy_assets")


class PackageError(ValueError):
    """A project package cannot be written or read, and why."""


def _config() -> dict[str, Any]:
    return read_setting("project_package")


def schema_version() -> int:
    """Return the declared schema version of the package format."""
    return int(_config()["schema_version"])


def _references(value: Any, keys: frozenset[str]) -> list[str]:
    """Collect the deliverable paths a parsed section names, in order."""
    found: list[str] = []
    if isinstance(value, dict):
        for key, item in value.items():
            if key in keys:
                found.extend(_listed(key, item))
            else:
                found.extend(_references(item, keys))
    elif isinstance(value, list):
        for item in value:
            found.extend(_references(item, keys))
    return found


def _listed(key: str, item: Any) -> list[str]:
    if isinstance(item, str):
        return [item]
    if isinstance(item, list) and all(isinstance(p, str) for p in item):
        return list(item)
    raise PackageError(
        f"the section key {key!r} must hold a path or a list of paths."
    )


def _relative(name: str, section: str) -> str:
    """Return ``name`` as a safe relative posix path, or refuse it."""
    pure = Path(name)
    if (
        not name
        or pure.is_absolute()
        or name.startswith(("/", "\\"))
        or ".." in pure.parts
    ):
        raise PackageError(
            f"section {section!r} references {name!r}: a deliverable path "
            "must be relative to assets_root and stay inside it."
        )
    return pure.as_posix()


def _require(value: str | Path | None, what: str) -> Path:
    if not value:
        raise PackageError(
            f"no {what} was declared: pass it explicitly; the package "
            "has no default location."
        )
    return Path(value)


def _snapshot(source: Path, target: Path) -> None:
    """Copy the database ``source`` to ``target``, every table of it."""
    with (
        closing(sqlite3.connect(source)) as held,
        closing(sqlite3.connect(target)) as copy,
    ):
        try:
            held.backup(copy)
        except sqlite3.DatabaseError as exc:
            raise PackageError(f"{source.name} is not a .kepy: {exc}") from exc


def _read_sections(store: Path) -> dict[str, dict[str, Any]]:
    """Return every section of ``store`` with its history; write nothing."""
    kepygit = load_backend(BACKEND, why="read the project .kepy")
    documents: dict[str, dict[str, Any]] = {}
    # KepyGit declares its tables on the connection it is given, so it reads
    # an in-memory copy and the store keeps exactly the tables it had.
    with (
        closing(sqlite3.connect(store)) as held,
        closing(sqlite3.connect(":memory:")) as scratch,
    ):
        held.backup(scratch)
        git = kepygit.KepyGit(scratch)
        for name in git.paths():
            history = git.versions(name)
            documents[name] = {
                "latest": history[-1].version,
                "versions": [
                    {
                        "version": item.version,
                        "sha256": item.sha256,
                        "created_at": item.created_at,
                        "changed": item.changed,
                        "author": item.author,
                        "text": git.content(name, item.version),
                    }
                    for item in history
                ],
            }
    return documents


def _marks(values: list[str]) -> str:
    return ",".join("?" * len(values))


def _narrow(store: Path, chosen: list[str]) -> None:
    """Keep only the ``chosen`` sections and their assets in ``store``."""
    documents = _read_sections(store)
    texts = [
        item["text"]
        for name in chosen
        for item in documents[name]["versions"]
    ]
    with closing(sqlite3.connect(store)) as conn:
        tables = [
            str(row[0])
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table'"
            )
        ]
        for table in tables:
            if table not in SECTION_TABLES:
                conn.execute(f'DROP TABLE "{table}"')
        conn.execute(
            "DELETE FROM kepy_versions "
            f"WHERE path NOT IN ({_marks(chosen)})",
            chosen,
        )
        blocks = {
            digest
            for (manifest,) in conn.execute(
                "SELECT manifest FROM kepy_versions"
            )
            for digest in json.loads(manifest)
        }
        _keep(conn, "kepy_blobs", blocks)
        if "kepy_assets" in tables:
            named = {
                str(digest)
                for (digest,) in conn.execute("SELECT sha256 FROM kepy_assets")
                if any(str(digest) in text for text in texts)
            }
            _keep(conn, "kepy_assets", named)
        conn.commit()
        conn.execute("VACUUM")


def _keep(conn: sqlite3.Connection, table: str, digests: set[str]) -> None:
    """Delete every row of ``table`` whose digest is not in ``digests``."""
    gone = [
        (digest,)
        for (digest,) in conn.execute(f'SELECT sha256 FROM "{table}"')
        if digest not in digests
    ]
    conn.executemany(f'DELETE FROM "{table}" WHERE sha256 = ?', gone)


def _latest_text(document: dict[str, Any]) -> str:
    return str(document["versions"][-1]["text"])


def _collect(
    documents: dict[str, dict[str, Any]], keys: frozenset[str]
) -> dict[str, list[str]]:
    """Map each referenced deliverable to the sections that name it."""
    referenced: dict[str, list[str]] = {}
    for name, document in documents.items():
        try:
            parsed = json.loads(_latest_text(document))
        except ValueError:
            continue
        for raw in _references(parsed, keys):
            asset = _relative(raw, name)
            owners = referenced.setdefault(asset, [])
            if name not in owners:
                owners.append(name)
    return referenced


def package_project(
    kepy_path: str | Path | None,
    zepy_path: str | Path | None,
    *,
    assets_root: str | Path | None = None,
    sections: list[str] | None = None,
    title: str = "",
    app: str = "",
) -> Path:
    """Seal a project ``.kepy`` and its deliverables into one ``.zepy``.

    Args:
        kepy_path: The project store. Never defaulted.
        zepy_path: The archive to write, ending in ``.zepy``. Never
            defaulted.
        assets_root: The folder the sections' deliverable paths are
            relative to. Required when any section references one.
        sections: Document paths to include; the whole store when ``None``.
        title: Human title for the manifest.
        app: The application that wrote the package.

    Returns:
        The archive path.

    Raises:
        PackageError: A path was not declared, the store is missing or is
            no database, a named section is absent, a reference escapes
            ``assets_root`` or names a file that does not exist.
    """
    source = _require(kepy_path, "project .kepy")
    target = _require(zepy_path, "target .zepy")
    if target.suffix.lower() != zepy.ZEPY_SUFFIX:
        raise PackageError(f"{target.name} must end in {zepy.ZEPY_SUFFIX}.")
    if not source.is_file():
        raise PackageError(f"project .kepy not found: {source}")
    settings = _config()
    with tempfile.TemporaryDirectory(prefix="epy_project_zepy_") as scratch:
        stage = Path(scratch)
        store = stage / settings["store_member"]
        _snapshot(source, store)
        documents = _read_sections(store)
        if sections is not None:
            unknown = [name for name in sections if name not in documents]
            if unknown:
                raise PackageError(
                    f"{source.name} holds no section named "
                    + ", ".join(repr(name) for name in unknown)
                    + f"; it holds {list(documents)}."
                )
            _narrow(store, list(sections))
            documents = {name: documents[name] for name in sections}
        referenced = _collect(documents, frozenset(settings["reference_keys"]))
        root = _require(assets_root, "assets_root") if referenced else None
        for asset, owners in referenced.items():
            held = cast("Path", root) / asset
            if not held.is_file():
                raise PackageError(
                    f"the deliverable {asset!r} referenced by "
                    f"{', '.join(repr(o) for o in owners)} is not under "
                    f"{root}."
                )
            copy = stage / settings["assets_prefix"] / asset
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes(held.read_bytes())
        return zepy.pack(
            stage,
            target,
            kind=str(settings["kind"]),
            app=app,
            title=title,
            store=source.name,
            metadata={
                "schema_version": int(settings["schema_version"]),
                "references": referenced,
            },
        )


def read_project_package(zepy_path: str | Path | None) -> dict[str, Any]:
    """Read a project ``.zepy``: its sections and its asset listing.

    Returns:
        ``{"schema_version", "title", "app", "documents", "assets"}``.
        ``documents`` maps each section path to ``{"latest", "versions"}``
        with every version's text and metadata; ``assets`` lists
        ``{"path", "bytes", "sha256", "referenced_by"}`` per deliverable.

    Raises:
        PackageError: The path was not declared, the archive is not
            intact, is not a project package, or carries another schema.
    """
    archive = _require(zepy_path, "project .zepy")
    settings = _config()
    try:
        manifest = zepy.read_manifest(archive)
        problems = zepy.verify(archive)
    except (ValueError, OSError) as exc:
        raise PackageError(str(exc)) from exc
    if problems:
        raise PackageError(
            f"{archive.name} is not intact: " + "; ".join(problems[:5])
        )
    if manifest.get("kind") != settings["kind"]:
        raise PackageError(f"{archive.name} is not a project package.")
    if manifest.get("schema_version") != settings["schema_version"]:
        raise PackageError(
            f"{archive.name} has schema {manifest.get('schema_version')!r}; "
            f"this reader supports {settings['schema_version']}."
        )
    with (
        zipfile.ZipFile(archive) as handle,
        tempfile.TemporaryDirectory(prefix="epy_project_zepy_") as scratch,
    ):
        store = Path(handle.extract(settings["store_member"], scratch))
        documents = _read_sections(store)
    prefix = str(settings["assets_prefix"])
    assets = [
        {
            "path": name[len(prefix) :],
            "bytes": entry["bytes"],
            "sha256": entry["sha256"],
            "referenced_by": manifest["references"][name[len(prefix) :]],
        }
        for name, entry in manifest["files"].items()
        if name.startswith(prefix)
    ]
    return {
        "schema_version": manifest["schema_version"],
        "title": manifest.get("title", ""),
        "app": manifest.get("app", ""),
        "documents": documents,
        "assets": assets,
    }


def restore_project_package(
    zepy_path: str | Path | None,
    kepy_path: str | Path | None,
    assets_root: str | Path | None,
) -> Path:
    """Rebuild a project ``.kepy`` and its deliverables from a package.

    The store is written back exactly as it was packaged, every table of
    it, and the deliverables are extracted under ``assets_root``.

    Args:
        zepy_path: The project package to read.
        kepy_path: The new store. It must not exist.
        assets_root: The folder to extract the deliverables into. No
            deliverable may already exist there.

    Returns:
        The new ``.kepy`` path.

    Raises:
        PackageError: A path was not declared, the target store or a
            target deliverable already exists, or the package is not a
            readable project package.
    """
    archive = _require(zepy_path, "project .zepy")
    store = _require(kepy_path, "target .kepy")
    root = _require(assets_root, "assets_root")
    content = read_project_package(archive)
    if store.exists():
        raise PackageError(
            f"{store.name} already exists: restore never overwrites a "
            "project .kepy."
        )
    taken = [
        a["path"] for a in content["assets"] if (root / a["path"]).exists()
    ]
    if taken:
        raise PackageError(
            f"{root} already holds {taken}: restore never overwrites a "
            "deliverable."
        )
    settings = _config()
    prefix = str(settings["assets_prefix"])
    store.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(archive) as handle:
        store.write_bytes(handle.read(settings["store_member"]))
        for asset in content["assets"]:
            target = root / asset["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.read(prefix + asset["path"]))
    return store
