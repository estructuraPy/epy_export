"""The Markdown/Quarto insert palette shared by the editors.

Every editor of the family (epy_reports, epy_slides, epy_papers) drops
templates at the caret -- a figure, a table, an equation, a link, a
callout -- selects the placeholder token the user types over, and lists
the cross-reference labels of the buffer. That was a ``_snippets.py`` in
two applications, differing only in what each one added on top.

Nothing here draws anything: the templates, the token to select after
each one and the es/en names of a label kind are declared data in
``_config/_settings/snippets.epyson``; this module reads that file and
finds labels. The front-matter helpers live in ``_core/_frontmatter``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

__all__ = [
    "Label",
    "SnippetError",
    "callout_kinds",
    "callout_template",
    "find_labels",
    "image_markdown",
    "kind_description",
    "label_kinds",
    "primary_placeholder",
    "template",
]

SETTINGS = Path(__file__).resolve().parents[2] / "_config" / "_settings"
LANGUAGES = ("es", "en")


class SnippetError(ValueError):
    """A snippet, kind or language the palette does not declare."""


@dataclass(frozen=True)
class Label:
    """A Quarto cross-reference label extracted from a buffer."""

    kind: str  # one of the declared kinds: fig / tbl / eq / sec
    name: str  # full label, e.g. ``fig-capacity``


@lru_cache(maxsize=1)
def _data() -> dict[str, Any]:
    return json.loads(
        (SETTINGS / "snippets.epyson").read_text(encoding="utf-8")
    )


@lru_cache(maxsize=1)
def _label_re() -> re.Pattern[str]:
    return re.compile(_data()["label_pattern"])


def _named(group: str, name: str) -> Any:
    declared = _data()[group]
    if name not in declared:
        raise SnippetError(
            f"{group}: {name!r} is not declared; the palette declares "
            f"{sorted(declared)}"
        )
    return declared[name]


def find_labels(text: str) -> list[Label]:
    """Extract every Quarto label in document order, de-duplicated."""
    seen: set[str] = set()
    out: list[Label] = []
    for match in _label_re().finditer(text):
        name = match.group("label")
        if name in seen:
            continue
        seen.add(name)
        out.append(Label(kind=match.group("kind"), name=name))
    return out


def label_kinds() -> tuple[str, ...]:
    """Return the label kinds the palette declares, in declared order."""
    return tuple(_data()["kinds"])


def kind_description(kind: str, language: str) -> str:
    """Return the name of a label ``kind`` in ``language`` (``es``/``en``).

    Raises:
        SnippetError: When the kind or the language is not declared.
    """
    names = _named("kinds", kind)
    if language not in LANGUAGES:
        raise SnippetError(
            f"language {language!r} is not declared; use one of {LANGUAGES}"
        )
    return str(names[language])


def template(name: str) -> str:
    """Return one block template (figure, table, equation, code, link...).

    Raises:
        SnippetError: Naming the declared templates when ``name`` is not one.
    """
    return str(_named("templates", name))


def callout_kinds() -> tuple[str, ...]:
    """Return the callout kinds the palette declares, in declared order."""
    return tuple(_data()["callouts"])


def callout_template(kind: str) -> str:
    """Return the fenced-callout template of ``kind``.

    Raises:
        SnippetError: Naming the declared kinds when ``kind`` is not one.
    """
    return str(_named("callouts", kind))


def primary_placeholder(name: str) -> str:
    """Return the token to select after inserting template ``name``.

    Raises:
        SnippetError: When ``name`` has no declared token.
    """
    return str(_named("primary_placeholder", name))


def image_markdown(caption: str, path: str, label: str, width: str) -> str:
    """Return the Markdown of an inserted figure with its label and width."""
    return template("image_markdown").format(
        caption=caption, path=path, label=label, width=width
    )
