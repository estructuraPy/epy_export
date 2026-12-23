"""Sequential cross-reference label numbers for the Markdown editors."""

from __future__ import annotations

from epy_export._core._markdown_writers._snippets import find_labels

__all__ = ["next_label_suffix"]


def next_label_suffix(text: str, kind: str) -> str:
    """Return the next sequential integer suffix for ``kind`` labels.

    Scans every Quarto label of the given kind in ``text`` (``fig``,
    ``tbl``, ``eq``, ``sec``). Among suffixes that are pure integers,
    returns ``str(max + 1)``; ``"1"`` when none exists.

    Args:
        text: Full Markdown buffer contents.
        kind: Label kind, one of the declared kinds.

    Returns:
        Short sequential string, e.g. ``"3"`` when ``{#fig-1}`` and
        ``{#fig-2}`` are already present.
    """
    prefix = f"{kind}-"
    ints = [
        int(label.name[len(prefix) :])
        for label in find_labels(text)
        if label.kind == kind and label.name[len(prefix) :].isdigit()
    ]
    return str(max(ints) + 1) if ints else "1"
