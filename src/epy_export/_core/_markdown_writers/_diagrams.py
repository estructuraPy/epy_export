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

import html as _html
import re
from collections.abc import Collection
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

__all__ = [
    "DiagramBlock",
    "DiagramError",
    "DiagramImageOwner",
    "DiagramOwner",
    "IMAGE_FORMATS",
    "expand_blocks",
    "expand_blocks_as_images",
    "fence",
    "find_blocks",
    "refuse_unknown_kind",
    "write_image",
]

IMAGE_FORMATS = ("svg", "png", "pdf")
"""The picture formats a diagram can be written in."""

_FENCE_RE = re.compile(
    r"^(?P<indent>[ \t]*)(?P<ticks>`{3,}|~{3,})[ \t]*\{?\.?"
    r"(?:(?P<owner_form>diagram)[ \t]+)?"
    r"(?P<kind>[A-Za-z][\w-]*)(?P<rest>[^\n}]*)\}?[ \t]*\n"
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

    def diagram_kind_of(self, source: str) -> str:
        """Return the one kind ``source`` belongs to.

        Raises:
            DiagramError: When the source opens as no kind or as several.
        """
        ...

    def diagram_validate(self, kind: str, source: str) -> None:
        """Raise ``DiagramError`` (or a ``ValueError``) on a bad source."""
        ...

    def diagram_html(
        self,
        kind: str,
        source: str,
        identity_id: str,
        language: str,
        *,
        searchable: bool = False,
    ) -> str:
        """Return a static, offline HTML fragment for the diagram.

        With ``searchable`` the drawing keeps its text as text (a subset of
        the identity font is embedded), so a PDF printed from it can be
        searched and copied.
        """
        ...


class DiagramImageOwner(DiagramOwner, Protocol):
    """An owner that also draws a diagram into an image file."""

    def diagram_write(
        self,
        kind: str,
        source: str,
        identity_id: str,
        language: str,
        path: Path,
    ) -> Path:
        """Write the drawing to ``path``; its suffix picks the format."""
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
        caption: The text after the kind in the owner's
            ``diagram <kind> <caption>`` form; empty in the other forms.
    """

    kind: str
    source: str
    start: int
    end: int
    line: int
    caption: str = ""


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
    ``{kind}`` and ``{.kind ...}`` attribute forms are read as ``kind``, and
    the owner's own ``diagram <kind> <caption>`` form is read with its
    caption.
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
                caption=(
                    match.group("rest").strip()
                    if match.group("owner_form")
                    else ""
                ),
            )
        )
    return blocks


def fence(owner: DiagramOwner, kind: str, source: str) -> str:
    """Return the fenced block that inserts ``source`` as ``kind``.

    The block is written in the suite's one form, ``diagram <kind>``, which
    both render engines read.

    Raises:
        DiagramError: On an unknown kind or a source the owner rejects.
    """
    refuse_unknown_kind(owner, kind)
    owner.diagram_validate(kind, source)
    return f"```diagram {kind}\n{source.rstrip()}\n```\n"


def expand_blocks(
    markdown: str,
    owner: DiagramOwner,
    identity_id: str,
    language: str,
    *,
    searchable: bool = False,
) -> str:
    """Replace every diagram block by the owner's static HTML.

    The replacement is a raw-HTML fence, which the HTML and Qt-print paths
    pass through untouched. No block means the text comes back unchanged.
    With ``searchable`` the owner draws the text as text, kept as text (and
    searchable) in a printed PDF.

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
        if searchable:
            html = owner.diagram_html(
                block.kind,
                block.source,
                identity_id,
                language,
                searchable=True,
            )
        else:
            html = owner.diagram_html(
                block.kind, block.source, identity_id, language
            )
        out.append(markdown[cursor : block.start])
        if block.caption:
            html = (
                f"<figure>{html}<figcaption>"
                f"{_html.escape(block.caption)}</figcaption></figure>"
            )
        out.append(f"```{{=html}}\n{html}\n```")
        cursor = block.end
    out.append(markdown[cursor:])
    return "".join(out)


def write_image(
    owner: DiagramImageOwner,
    kind: str,
    source: str,
    identity_id: str,
    language: str,
    path: Path,
) -> Path:
    """Draw one diagram into an image file through the owner.

    The suffix of ``path`` (``.svg``, ``.png`` or ``.pdf``) picks the format.

    Raises:
        DiagramError: On a suffix that is no image format, an unknown kind
            or a source the owner rejects.
    """
    suffix = path.suffix.lstrip(".").lower()
    if suffix not in IMAGE_FORMATS:
        raise DiagramError(
            f"unsupported diagram image format {suffix!r}; use one of "
            f"{list(IMAGE_FORMATS)}"
        )
    refuse_unknown_kind(owner, kind)
    owner.diagram_validate(kind, source)
    return owner.diagram_write(kind, source, identity_id, language, path)


def expand_blocks_as_images(
    markdown: str,
    owner: DiagramImageOwner,
    identity_id: str,
    language: str,
    folder: Path,
    image_format: str = "png",
) -> str:
    """Replace every diagram block by an image link to a file in ``folder``.

    For the routes that cannot carry HTML (DOCX, LaTeX, Pandoc PDF): the
    fence would otherwise stay as code. Files are named ``diagram_<n>``
    in document order. No block means the text comes back unchanged.

    Raises:
        DiagramError: Naming the line and kind of a block the owner
            rejects, or an unknown ``image_format``.
    """
    if image_format not in IMAGE_FORMATS:
        raise DiagramError(
            f"unsupported diagram image format {image_format!r}; use one "
            f"of {list(IMAGE_FORMATS)}"
        )
    blocks = find_blocks(markdown, owner.diagram_kinds())
    out: list[str] = []
    cursor = 0
    for number, block in enumerate(blocks, start=1):
        target = folder / f"diagram_{number}.{image_format}"
        try:
            write_image(
                owner,
                block.kind,
                block.source,
                identity_id,
                language,
                target,
            )
        except ValueError as error:
            raise DiagramError(
                f"{block.kind} diagram at line {block.line}: {error}"
            ) from error
        out.append(markdown[cursor : block.start])
        out.append(f"![{block.caption}]({target.as_posix()})")
        cursor = block.end
    out.append(markdown[cursor:])
    return "".join(out)
