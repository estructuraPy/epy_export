"""Design components rewritten into structures Word and PowerPoint keep.

The pptx and docx writers ignore the CSS that styles the design
components (cards, big stats, timelines ...), so a raw export flattens
them to anonymous text. This module rewrites the components into native
structures: a numbers-over-labels table, bold-titled blocks and plain
lists. It was copied byte for byte into epy_reports and epy_slides; it
lives here so both reach the same rewrite. Callouts and other fenced
divs are left untouched.
"""

from __future__ import annotations

import re

__all__ = ["collect_fenced_div", "simplify_components_for_export"]

_FENCE_RE = re.compile(r"^[ \t]*(```|~~~)")
_DIV_OPEN_RE = re.compile(r"^[ \t]*:::+[ \t]*\{")
_DIV_CLOSE_RE = re.compile(r"^[ \t]*:::+[ \t]*$")
_COMPONENT_OPEN_RE = re.compile(
    r"^[ \t]*:::+[ \t]*\{[^}]*\.(?P<cls>"
    r"stats|stat|cards|card|timeline|agenda|lead|muted|accent"
    r"|verdict|checklist)\b[^}]*\}"
    r"[ \t]*$"
)
_BOLD_RE = re.compile(r"\*\*(?P<text>.+?)\*\*")
_STAT_LABEL_RE = re.compile(r"\[(?P<text>[^\]]+)\]\{\.stat-label\}")
_CARD_HEAD_RE = re.compile(r"^[ \t]*#{1,6}[ \t]+(?P<text>.+?)[ \t]*$")


def collect_fenced_div(lines: list[str], start: int) -> tuple[list[str], int]:
    """Return the inner lines of the fenced div opened at ``start``.

    Args:
        lines: The document, one entry per line.
        start: Index of the opening ``::: {...}`` line.

    Returns:
        The body (nested divs kept) and the index just past the matching
        close fence; ``len(lines)`` when the div is never closed.
    """
    body: list[str] = []
    depth = 1
    j = start + 1
    while j < len(lines):
        line = lines[j]
        if _DIV_OPEN_RE.match(line):
            depth += 1
            body.append(line)
        elif _DIV_CLOSE_RE.match(line):
            depth -= 1
            if depth == 0:
                return body, j + 1
            body.append(line)
        else:
            body.append(line)
        j += 1
    return body, j


def _stats_to_table(inner: list[str]) -> list[str]:
    """Render a ``.stats`` block as a 2-row pipe table (numbers / labels)."""
    numbers: list[str] = []
    labels: list[str] = []
    i = 0
    while i < len(inner):
        if _COMPONENT_OPEN_RE.match(inner[i]) and ".stat" in inner[i]:
            body, i = collect_fenced_div(inner, i)
            num = next(
                (m.group("text") for m in map(_BOLD_RE.search, body) if m),
                "",
            )
            label = ""
            for line in body:
                lm = _STAT_LABEL_RE.search(line)
                if lm:
                    label = lm.group("text")
                    break
                stripped = line.strip()
                if stripped and not _BOLD_RE.fullmatch(stripped):
                    label = stripped
            numbers.append(f"**{num}**" if num else "")
            labels.append(label)
        else:
            i += 1
    if not numbers:
        return []
    header = "| " + " | ".join(numbers) + " |"
    sep = "|" + "|".join([":--:"] * len(numbers)) + "|"
    label_row = "| " + " | ".join(labels) + " |"
    return ["", header, sep, label_row, ""]


def _cards_to_blocks(inner: list[str]) -> list[str]:
    """Render a ``.cards`` block as bold-titled paragraphs, one per card."""
    out: list[str] = []
    i = 0
    while i < len(inner):
        if _COMPONENT_OPEN_RE.match(inner[i]) and ".card" in inner[i]:
            body, i = collect_fenced_div(inner, i)
            out.append("")
            for line in body:
                hm = _CARD_HEAD_RE.match(line)
                if hm:
                    out.append(f"**{hm.group('text')}**")
                    out.append("")
                else:
                    out.append(line)
            out.append("")
        else:
            i += 1
    return out


def simplify_components_for_export(source: str) -> str:
    """Rewrite design components into Word/PowerPoint-friendly structures.

    Big stats become a numbers-over-labels table, cards become bold-titled
    blocks, and the remaining component wrappers (timeline, agenda ...)
    are unwrapped so their list or text survives. Callouts and other
    fenced divs are left untouched; fenced code is never rewritten.

    Args:
        source: The Markdown source.

    Returns:
        The rewritten source, ending in a newline when ``source`` did.
    """
    lines = source.splitlines()
    out: list[str] = []
    in_fence = False
    i = 0
    while i < len(lines):
        line = lines[i]
        if _FENCE_RE.match(line):
            in_fence = not in_fence
            out.append(line)
            i += 1
            continue
        if in_fence:
            out.append(line)
            i += 1
            continue
        m = _COMPONENT_OPEN_RE.match(line)
        if m:
            cls = m.group("cls")
            inner, i = collect_fenced_div(lines, i)
            if cls == "stats":
                out.extend(_stats_to_table(inner))
            elif cls == "cards":
                out.extend(_cards_to_blocks(inner))
            else:
                out.extend(inner)
            continue
        out.append(line)
        i += 1
    return "\n".join(out) + ("\n" if source.endswith("\n") else "")
