"""The two insert actions every document editor offers for design blocks.

Reports, slides and papers each carried the same two methods: insert a
design block (card, big stat, timeline, ...) and insert a disclosure note.
They are written once here; an editor mixes the class in, names the blocks
it publishes and keeps its own ``_insert_template``.
"""

from __future__ import annotations

from typing import Protocol

from epy_export._core._styles._design import design_block, disclosure_block

__all__ = ["DesignInsertMixin"]


class _Inserter(Protocol):
    """What the mixin needs from the editor it is mixed into."""

    DESIGN_KINDS: tuple[str, ...]

    def _insert_template(self, skeleton: str, token: str, /) -> None:
        """Insert ``skeleton`` at the cursor and select ``token``."""
        ...


class DesignInsertMixin:
    """Insert actions for the design vocabulary.

    Attributes:
        DESIGN_KINDS: The design blocks the editor publishes; the class
            that mixes this in sets it.
    """

    DESIGN_KINDS: tuple[str, ...] = ()

    def insert_design_block(
        self: _Inserter, kind: str = "stat"
    ) -> None:
        """Insert a shared design block (card, big stat, timeline, ...).

        Raises:
            DesignBlockError: Naming the blocks, when ``kind`` is not one
                the editor publishes.
        """
        skeleton, token = design_block(kind, self.DESIGN_KINDS)
        self._insert_template(skeleton, token)

    def insert_disclosure(self: _Inserter, kind: str = "ai") -> None:
        """Insert a disclosure note (AI use, document integrity, ...).

        Raises:
            DesignBlockError: Naming the presets, when ``kind`` is not one.
        """
        skeleton, token = disclosure_block(kind)
        self._insert_template(skeleton, token)
