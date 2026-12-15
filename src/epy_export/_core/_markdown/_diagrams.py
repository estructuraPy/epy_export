"""Diagram fenced blocks, expanded through the one owner of the vocabulary.

``epy_docs`` owns the diagram vocabulary: the kinds, the source syntax,
the es/en names, the identity theme and the vendored offline asset. This
module owns only what an export engine must do with a diagram block: find
the fence, ask the owner to validate and render it, and put the rendered
static HTML in its place. There is no renderer here and no list of kinds:
a kind is a diagram kind because the owner says so.

The owner is reached through :class:`DiagramOwner`; the binding to
``epy_docs`` lives in ``epy_suite_connect``.
"""

from __future__ import annotations

import re
from collections.abc import Collection
from dataclasses import dataclass
from typing import Protocol

__all__ = [
    "DiagramBlock",
    "DiagramError",
    "DiagramOwner",
    "expand_blocks",
    "fence",
    "find_blocks",
    "refuse_unknown_kind",
]

_FENCE_RE = re.compile(
    r"^(?P<indent>[ \t]*)(?P<ticks>`{3,}|~{3,})[ \t]*\{?\.?"
    r"(?P<kind>[A-Za-z][\w-]*)[^\n}]*\}?[ \t]*\n"
    r"(?P<body>.*?)^(?P=indent)(?P=ticks)[ \t]*$",
    re.MULTILINE | re.DOTALL,
)


class DiagramError(ValueError):
    """A diagram kind or block the owner does not accept."""


class DiagramOwner(Protocol):
    """What the engine needs from the owner of the diagram vocabulary."""

    def diagram_kinds(self) -> tuple[str, ...]:
        """Return the kind ids, in the owner's order."""
        ...

    def diagram_kind_name(self, kind: str, language: str) -> str:
        """Return the display name of ``kind`` in ``language``."""
        ...

    def diagram_sample(self, kind: str, language: str) -> str:
        """Return a valid starter source for ``kind``."""
        ...

    def diagram_validate(self, kind: str, source: str) -> None:
        """Raise ``DiagramError`` (or a ``ValueError``) on a bad source."""
        ...

    def diagram_html(
        self, kind: str, source: str, identity_id: str, language: str
    ) -> str:
        """Return a static, offline HTML fragment for the diagram."""
        ...


@dataclass(frozen=True)
class DiagramBlock:
    """A fenced diagram block found in a Markdown source.

    Attributes:
        kind: The owner's kind id taken from the fence.
        source: The diagram source between the fences.
        start: Offset of the opening fence in the Markdown.
        end: Offset just past the closing fence.
        line: One-based line of the opening fence.
    """

    kind: str
    source: str
    start: int
    end: int
    line: int


def refuse_unknown_kind(owner: DiagramOwner, kind: str) -> None:
    """Refuse a kind the owner does not publish, naming it.

    Raises:
        DiagramError: Naming ``kind`` and the kinds the owner offers.
    """
    kinds = owner.diagram_kinds()
    if kind not in kinds:
        raise DiagramError(
            f"unknown diagram kind {kind!r}; the owner offers {list(kinds)}"
        )


def find_blocks(markdown: str, kinds: Collection[str]) -> list[DiagramBlock]:
    """Return the fenced blocks whose language is one of ``kinds``.

    A fence with any other language is ordinary code and is left alone.
    ``{kind}`` and ``{.kind ...}`` attribute forms are read as ``kind``.
    """
    blocks: list[DiagramBlock] = []
    for match in _FENCE_RE.finditer(markdown):
        kind = match.group("kind")
        if kind not in kinds:
            continue
        blocks.append(
            DiagramBlock(
                kind=kind,
                source=match.group("body").rstrip("\n"),
                start=match.start(),
                end=match.end(),
                line=markdown.count("\n", 0, match.start()) + 1,
            )
        )
    return blocks


def fence(owner: DiagramOwner, kind: str, source: str) -> str:
    """Return the fenced block that inserts ``source`` as ``kind``.

    Raises:
        DiagramError: On an unknown kind or a source the owner rejects.
    """
    refuse_unknown_kind(owner, kind)
    owner.diagram_validate(kind, source)
    return f"```{kind}\n{source.rstrip()}\n```\n"


def expand_blocks(
    markdown: str, owner: DiagramOwner, identity_id: str, language: str
) -> str:
    """Replace every diagram block by the owner's static HTML.

    The replacement is a raw-HTML fence, which the HTML and Qt-print paths
    pass through untouched. No block means the text comes back unchanged.

    Raises:
        DiagramError: Naming the line and kind of a block the owner rejects.
    """
    blocks = find_blocks(markdown, owner.diagram_kinds())
    out: list[str] = []
    cursor = 0
    for block in blocks:
        try:
            owner.diagram_validate(block.kind, block.source)
        except ValueError as error:
            raise DiagramError(
                f"{block.kind} diagram at line {block.line}: {error}"
            ) from error
        html = owner.diagram_html(
            block.kind, block.source, identity_id, language
        )
        out.append(markdown[cursor : block.start])
        out.append(f"```{{=html}}\n{html}\n```")
        cursor = block.end
    out.append(markdown[cursor:])
    return "".join(out)
