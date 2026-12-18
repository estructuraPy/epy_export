"""The one-project ``.zepy``: every ``.kepy`` section plus its deliverables.

One project is ONE ``.kepy`` and ONE ``.zepy``. Each library writes its
own section of the ``.kepy`` through ``epy_kepygit``; this module seals
the whole store, with each section's full version history, together with
the rendered deliverables those sections reference, and reads it back.

A section is a document of the store. When its latest version is JSON,
the values under the keys declared in ``_config/_settings/
project_package`` (``reference_keys``) are paths of deliverables,
relative to the ``assets_root`` the caller names. Nothing is defaulted:
a missing path, a missing deliverable, an escaping path and an unknown
section are each refused by name.
"""

from __future__ import annotations

import json
import tempfile
import zipfile
from pathlib import Path
from typing import Any, cast

from epy_export import zepy
from epy_export._core._backends import load_backend

__all__ = [
    "PackageError",
    "package_project",
    "read_project_package",
    "restore_project_package",
    "schema_version",
]

BACKEND = "epy_kepygit"
SETTINGS = Path(__file__).resolve().parents[2] / "_config" / "_settings"


class PackageError(ValueError):
    """A project package cannot be written or read, and why."""


def _config() -> dict[str, Any]:
    text = (SETTINGS / "project_package.epyson").read_text(encoding="utf-8")
    return cast("dict[str, Any]", json.loads(text))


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


def _read_sections(
    kepy_path: Path, wanted: list[str] | None
) -> dict[str, dict[str, Any]]:
    kepygit = load_backend(BACKEND, why="package the project .kepy")
    documents: dict[str, dict[str, Any]] = {}
    with kepygit.KepyGit(kepy_path) as git:
        present = list(git.paths())
        chosen = present if wanted is None else list(wanted)
        unknown = [name for name in chosen if name not in present]
        if unknown:
            raise PackageError(
                f"{kepy_path.name} holds no section named "
                + ", ".join(repr(name) for name in unknown)
                + f"; it holds {present}."
            )
        for name in chosen:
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
        sections: Document paths to include; every section when ``None``.
        title: Human title for the manifest.
        app: The application that wrote the package.

    Returns:
        The archive path.

    Raises:
        PackageError: A path was not declared, the store is missing, a
            named section is absent, a reference escapes ``assets_root``
            or names a file that does not exist.
    """
    source = _require(kepy_path, "project .kepy")
    target = _require(zepy_path, "target .zepy")
    if target.suffix.lower() != zepy.ZEPY_SUFFIX:
        raise PackageError(f"{target.name} must end in {zepy.ZEPY_SUFFIX}.")
    if not source.is_file():
        raise PackageError(f"project .kepy not found: {source}")
    settings = _config()
    documents = _read_sections(source, sections)
    referenced = _collect(documents, frozenset(settings["reference_keys"]))
    root = _require(assets_root, "assets_root") if referenced else None
    if root is not None:
        for asset, owners in referenced.items():
            if not (root / asset).is_file():
                raise PackageError(
                    f"the deliverable {asset!r} referenced by "
                    f"{', '.join(repr(o) for o in owners)} is not under "
                    f"{root}."
                )
    body = {
        "schema_version": int(settings["schema_version"]),
        "documents": documents,
        "references": referenced,
    }
    with tempfile.TemporaryDirectory(prefix="epy_project_zepy_") as scratch:
        stage = Path(scratch)
        (stage / settings["sections_member"]).write_text(
            json.dumps(body, ensure_ascii=False, separators=(", ", ": "))
            + "\n",
            encoding="utf-8",
        )
        for asset in referenced:
            copy = stage / settings["assets_prefix"] / asset
            copy.parent.mkdir(parents=True, exist_ok=True)
            copy.write_bytes((cast("Path", root) / asset).read_bytes())
        return zepy.pack(
            stage,
            target,
            kind=str(settings["kind"]),
            app=app,
            title=title,
            store=source.name,
            metadata={"schema_version": int(settings["schema_version"])},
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
    with zipfile.ZipFile(archive) as handle:
        body = json.loads(
            handle.read(settings["sections_member"]).decode("utf-8")
        )
    prefix = str(settings["assets_prefix"])
    assets = [
        {
            "path": name[len(prefix) :],
            "bytes": entry["bytes"],
            "sha256": entry["sha256"],
            "referenced_by": body["references"][name[len(prefix) :]],
        }
        for name, entry in manifest["files"].items()
        if name.startswith(prefix)
    ]
    return {
        "schema_version": body["schema_version"],
        "title": manifest.get("title", ""),
        "app": manifest.get("app", ""),
        "documents": body["documents"],
        "assets": assets,
    }


def restore_project_package(
    zepy_path: str | Path | None,
    kepy_path: str | Path | None,
    assets_root: str | Path | None,
) -> Path:
    """Rebuild a project ``.kepy`` and its deliverables from a package.

    Every version of every section is committed again, oldest first,
    through ``epy_kepygit``, so the text, number and digest of each
    version match the package. The deliverables are extracted under
    ``assets_root``.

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
    anonymous = [
        f"{name!r} version {item['version']}"
        for name, document in content["documents"].items()
        for item in document["versions"]
        if not item.get("author")
    ]
    if anonymous:
        raise PackageError(
            f"{', '.join(anonymous)} records no author: a restored version "
            "keeps who made it, and none is declared in the package."
        )
    kepygit = load_backend(BACKEND, why="restore the project .kepy")
    prefix = str(_config()["assets_prefix"])
    store.parent.mkdir(parents=True, exist_ok=True)
    with kepygit.KepyGit(store) as git:
        for name, document in content["documents"].items():
            for item in document["versions"]:
                made = git.commit(
                    name, item["text"], author=str(item["author"])
                )
                if (made.version, made.sha256) != (
                    item["version"],
                    item["sha256"],
                ):
                    raise PackageError(
                        f"section {name!r} version {item['version']} "
                        "could not be rebuilt identically."
                    )
    with zipfile.ZipFile(archive) as handle:
        for asset in content["assets"]:
            target = root / asset["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(handle.read(prefix + asset["path"]))
    return store
