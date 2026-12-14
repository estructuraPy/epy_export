"""Which layout keys engine X consumes, defers or ignores, read from data.

``_config/_settings/style_registry.epyson`` lists every key path of a
layout in one of four groups. A layout leaf that matches no entry is
refused by name, so a key added to the layout schema cannot be dropped
silently; the paired test proves each ``consumed`` entry is really read.
A ``consumed`` entry also names its reader, the part of the engine that
reads it: the stylesheet translator or the decoration drawer. A
``deferred`` entry is a key the engine does not draw yet, and it carries
the reason and the stage. Presentation ratios live next to it in
``style_rhythm.epyson``.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from epy_export._core._style._door import layout_error

__all__ = [
    "CONSUMED",
    "DECORATIONS",
    "STYLE",
    "Entry",
    "Registry",
    "classify",
    "consumed_paths",
    "leaf_paths",
    "matches",
    "registry",
    "rhythm",
]

SETTINGS = Path(__file__).resolve().parents[2] / "_config" / "_settings"
CONSUMED = "consumed"
STYLE = "style"
DECORATIONS = "decorations"
READERS = (STYLE, DECORATIONS)
GROUPS = (CONSUMED, "deferred", "metadata", "redundant")


@dataclass(frozen=True)
class Entry:
    """One registry line: a path pattern and what it is for.

    ``reader`` says which part of the engine reads a ``consumed`` path.
    """

    group: str
    path: str
    note: str
    reader: str


@dataclass(frozen=True)
class Registry:
    """The four groups of path patterns."""

    entries: tuple[Entry, ...]

    def group(self, name: str) -> tuple[Entry, ...]:
        """Return the entries of one group."""
        return tuple(e for e in self.entries if e.group == name)


def _read(stem: str) -> dict[str, Any]:
    return json.loads(
        (SETTINGS / f"{stem}.epyson").read_text(encoding="utf-8")
    )


@lru_cache(maxsize=1)
def registry() -> Registry:
    """Read the registry file once."""
    data = _read("style_registry")
    entries = []
    for group in GROUPS:
        for item in data[group]:
            note = (
                item.get("css")
                or item.get("reason")
                or item.get("stage")
                or ""
            )
            reader = item.get("reader", STYLE)
            if reader not in READERS:
                raise layout_error(
                    f"style registry: {item['path']}: reader {reader!r} is "
                    f"not one of {list(READERS)}"
                )
            entries.append(Entry(group, item["path"], note, reader))
    return Registry(tuple(entries))


@lru_cache(maxsize=1)
def _rhythm() -> Mapping[str, float]:
    data = _read("style_rhythm")
    return {
        key: float(value)
        for key, value in data.items()
        if key.endswith(("_ratio", "_em"))
    }


def rhythm() -> Mapping[str, float]:
    """Return the vertical-rhythm ratios of the engine."""
    return _rhythm()


def matches(pattern: str, path: str) -> bool:
    """Whether ``path`` fits ``pattern`` (``*`` is one segment)."""
    want = pattern.split(".")
    have = path.split(".")
    if want[-1] == "**":
        head = want[:-1]
        return len(have) > len(head) and _fits(head, have[: len(head)])
    return len(want) == len(have) and _fits(want, have)


def _fits(want: list[str], have: list[str]) -> bool:
    return all(w in ("*", h) for w, h in zip(want, have, strict=True))


def leaf_paths(style: Mapping[str, Any]) -> tuple[str, ...]:
    """Return the leaf paths of ``style``; a list is a leaf, not a branch."""
    found: list[str] = []

    def walk(node: Mapping[str, Any], prefix: str) -> None:
        for key, value in node.items():
            path = f"{prefix}.{key}" if prefix else key
            if isinstance(value, Mapping):
                walk(value, path)
            else:
                found.append(path)

    walk(style, "")
    return tuple(found)


def classify(path: str) -> Entry | None:
    """Return the registry entry that ``path`` matches, if any."""
    for entry in registry().entries:
        if matches(entry.path, path):
            return entry
    return None


def consumed_paths(
    style: Mapping[str, Any], reader: str = STYLE
) -> frozenset[str]:
    """Return the leaves of ``style`` that ``reader`` consumes.

    Every leaf is classified, whichever reader it belongs to, so an
    unknown key is refused here too.

    Args:
        style: A validated layout or composed style.
        reader: ``"style"`` (the stylesheet translator, the default) or
            ``"decorations"`` (the decoration drawer).

    Raises:
        LayoutError: Naming the first leaf that no registry entry covers.
    """
    if reader not in READERS:
        raise layout_error(
            f"style registry: reader {reader!r} is not one of "
            f"{list(READERS)}"
        )
    consumed = set()
    for path in leaf_paths(style):
        entry = classify(path)
        if entry is None:
            raise layout_error(
                f"layout {style.get('layout_id')!r}: {path}: key is not in "
                "the engine X style registry (add it to style_registry.epyson)"
            )
        if entry.group == CONSUMED and entry.reader == reader:
            consumed.add(path)
    return frozenset(consumed)
