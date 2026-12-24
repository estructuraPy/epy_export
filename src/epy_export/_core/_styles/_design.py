"""The design vocabulary shared by the document applications.

Reports, slides and papers expose the same insert options (lead text,
badges, cards, big stats, timelines, agendas and disclosures) and style
them from the active theme's ``css_vars``. The skeletons, the labels and
the component CSS live here once; an application chooses which blocks and
which CSS sections it publishes and keeps only that choice.

Markup vocabulary (Pandoc fenced divs / bracketed spans):

* ``::: {.card} ... :::`` -- a bordered card; group several in
  ``::: {.cards}``.
* ``::: {.stat}`` with ``**NUMBER**`` then a label -- a big number with a
  caption; group several in ``::: {.stats}``.
* ``[text]{.badge}`` -- a pill badge.
* ``::: {.timeline}`` over a bullet list -- a vertical timeline.
* ``::: {.agenda}`` over a list -- a numbered agenda.
* ``::: {.verdict .pass|.fail|.warn}`` -- a headline PASS/FAIL/WARN banner.
* ``::: {.checklist}`` over a task list -- a review punch-list.
* ``[text]{.badge .pass|.fail|.warn}`` -- a status pill.
* ``[text]{.lead}`` / ``[text]{.muted}`` -- emphasised / dimmed text.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from epy_export._core._styles._chrome import require_var, root_block

__all__ = [
    "BASE_BLOCKS",
    "DESIGN_BLOCK_LABELS",
    "DISCLOSURE_KINDS",
    "DISCLOSURE_PRESETS",
    "SECTIONS",
    "STATUS_BLOCKS",
    "DesignBlockError",
    "block_labels",
    "design_block",
    "design_css",
    "disclosure_block",
    "document_css",
]


class DesignBlockError(ValueError):
    """A design block or disclosure kind that is not one of the published."""


#: The blocks every application publishes.
BASE_BLOCKS: tuple[str, ...] = (
    "lead",
    "badge",
    "card",
    "cards",
    "stat",
    "stats",
    "timeline",
    "agenda",
)

#: The review blocks the report application adds.
STATUS_BLOCKS: tuple[str, ...] = ("verdict", "checklist")

# --- authoring skeletons --------------------------------------------------
# The same insert options are exposed by all the applications; only the
# output format (reveal.js / flowing document / journal manuscript) differs.

DESIGN_BLOCK_LABELS: dict[str, str] = {
    "lead": "Lead text",
    "badge": "Badge",
    "card": "Card",
    "cards": "Cards (grid)",
    "stat": "Big stat",
    "stats": "Big stats (row)",
    "timeline": "Timeline",
    "agenda": "Agenda",
    "verdict": "Verdict banner",
    "checklist": "Checklist",
}

_BLOCK_SKELETONS: dict[str, str] = {
    "lead": "\n[Lead sentence that frames the section.]{.lead}\n",
    "badge": "\n[NEW]{.badge}\n",
    "card": (
        "\n::: {.card}\n"
        "### Card title\n\n"
        "Card body text.\n"
        ":::\n"
    ),
    "cards": (
        "\n::::: {.cards}\n"
        ":::: {.card}\n"
        "### First\n\n"
        "Body text.\n"
        "::::\n"
        ":::: {.card}\n"
        "### Second\n\n"
        "Body text.\n"
        "::::\n"
        ":::: {.card}\n"
        "### Third\n\n"
        "Body text.\n"
        "::::\n"
        ":::::\n"
    ),
    "stat": (
        "\n::: {.stat}\n"
        "**42**\n\n"
        "[Metric label]{.stat-label}\n"
        ":::\n"
    ),
    "stats": (
        "\n::::: {.stats}\n"
        ":::: {.stat}\n"
        "**42**\n\n"
        "[First metric]{.stat-label}\n"
        "::::\n"
        ":::: {.stat}\n"
        "**7×**\n\n"
        "[Second metric]{.stat-label}\n"
        "::::\n"
        ":::: {.stat}\n"
        "**99%**\n\n"
        "[Third metric]{.stat-label}\n"
        "::::\n"
        ":::::\n"
    ),
    "timeline": (
        "\n::: {.timeline}\n"
        "- **2024** — First milestone.\n"
        "- **2025** — Second milestone.\n"
        "- **2026** — Third milestone.\n"
        ":::\n"
    ),
    "agenda": (
        "\n::: {.agenda}\n"
        "- First item\n"
        "- Second item\n"
        "- Third item\n"
        ":::\n"
    ),
    "verdict": (
        "\n::: {.verdict .pass}\n"
        "**PASS** — All checks within tolerance.\n"
        ":::\n"
    ),
    "checklist": (
        "\n::: {.checklist}\n"
        "- [x] First item verified\n"
        "- [x] Second item verified\n"
        "- [ ] Third item pending\n"
        ":::\n"
    ),
}

_BLOCK_TOKENS: dict[str, str] = {
    "lead": "Lead sentence that frames the section.",
    "badge": "NEW",
    "card": "Card title",
    "cards": "First",
    "stat": "42",
    "stats": "42",
    "timeline": "First milestone.",
    "agenda": "First item",
    "verdict": "All checks within tolerance.",
    "checklist": "First item verified",
}


def block_labels(kinds: tuple[str, ...]) -> dict[str, str]:
    """Return the labels of ``kinds``, in order.

    Raises:
        DesignBlockError: Naming the block, when one is not published.
    """
    unknown = [kind for kind in kinds if kind not in DESIGN_BLOCK_LABELS]
    if unknown:
        raise DesignBlockError(
            f"unknown design block {unknown[0]!r}; the blocks are "
            f"{sorted(DESIGN_BLOCK_LABELS)}"
        )
    return {kind: DESIGN_BLOCK_LABELS[kind] for kind in kinds}


def design_block(kind: str, kinds: tuple[str, ...]) -> tuple[str, str]:
    """Return ``(markdown_skeleton, select_token)`` for a design block.

    The skeleton uses Pandoc fenced-div / bracketed-span syntax so the same
    source renders in a reveal.js deck, a flowing document and a journal
    manuscript. ``select_token`` is the substring an editor should pre-select
    so the user can immediately type over the placeholder.

    Args:
        kind: The block wanted.
        kinds: The blocks the calling application publishes.

    Raises:
        DesignBlockError: Naming the blocks, when ``kind`` is not one.
    """
    if kind not in kinds:
        raise DesignBlockError(
            f"unknown design block {kind!r}; the blocks are {sorted(kinds)}"
        )
    return _BLOCK_SKELETONS[kind], _BLOCK_TOKENS[kind]


# --- disclosures ----------------------------------------------------------
# A disclosure is an insertable, theme-styled note (see the ``.disclosure``
# CSS in :func:`design_css`) that states a condition of use. It is NOT tied to
# AI: the presets below cover the common cases — AI assistance, document
# integrity, confidentiality and draft status — and the inserted text is fully
# editable, so any wording can replace a preset. All three sibling apps expose
# the same set from this one source of truth (only the output format differs).

DISCLOSURE_PRESETS: dict[str, tuple[str, str]] = {
    "ai": (
        "AI assistance",
        "This document was prepared with the assistance of AI; review its "
        "content before relying on it.",
    ),
    "integrity": (
        "Document integrity",
        "This document is valid only when used in its entirety; partial "
        "reproduction or extraction may misrepresent its content.",
    ),
    "confidential": (
        "Confidentiality",
        "Confidential — intended solely for the named recipient; do not "
        "distribute without authorization.",
    ),
    "draft": (
        "Draft",
        "Draft — provisional content, not for distribution and subject to "
        "change.",
    ),
}

DISCLOSURE_KINDS: tuple[str, ...] = tuple(DISCLOSURE_PRESETS)


def disclosure_block(kind: str = "ai") -> tuple[str, str]:
    """Return ``(markdown_skeleton, select_token)`` for a disclosure preset.

    The skeleton wraps the preset text in a ``::: {.disclosure}`` fenced div
    so it renders as a quiet, theme-styled note in every app.
    ``select_token`` is the body text an editor should pre-select so the
    user can immediately type over it.

    Raises:
        DesignBlockError: Naming the presets, when ``kind`` is not one.
    """
    if kind not in DISCLOSURE_PRESETS:
        raise DesignBlockError(
            f"unknown disclosure {kind!r}; the presets are "
            f"{list(DISCLOSURE_PRESETS)}"
        )
    _, text = DISCLOSURE_PRESETS[kind]
    skeleton = f"\n::: {{.disclosure}}\n{text}\n:::\n"
    return skeleton, text


# --- component CSS --------------------------------------------------------

#: The CSS sections, in the order they are emitted.
SECTIONS: tuple[str, ...] = ("components", "status", "disclosure", "flow")

_ALIASES = (
    "\n:root {"
    " --epy-primary: var(--link);"
    " --epy-fg: var(--fg);"
    " --epy-bg: var(--bg);"
    " --epy-soft: var(--bg-soft);"
    " --epy-border: var(--border);"
)
_STATUS_ALIASES = (
    " --epy-pass: var(--callout-tip-border);"
    " --epy-fail: var(--callout-caution-border);"
    " --epy-warn: var(--callout-warning-border);"
)


@dataclass(frozen=True)
class _Colours:
    """The theme values the component CSS is painted from."""

    bg: str
    fg: str
    heading: str
    primary: str
    border: str
    soft: str
    font_head: str
    pass_color: str = ""
    pass_bg: str = ""
    fail_color: str = ""
    fail_bg: str = ""
    warn_color: str = ""
    warn_bg: str = ""
    stat_scale: float | None = None


def _colours(
    css_vars: Mapping[str, str],
    theme_id: str,
    sections: tuple[str, ...],
    stat_scale: float | None,
) -> _Colours:
    """Read what ``sections`` need from the theme, refusing what it lacks."""
    unknown = [name for name in sections if name not in SECTIONS]
    if unknown:
        raise DesignBlockError(
            f"unknown design CSS section {unknown[0]!r}; the sections are "
            f"{list(SECTIONS)}"
        )

    def var(key: str) -> str:
        return require_var(css_vars, key, theme_id)

    base = {
        "bg": var("bg"),
        "fg": var("fg"),
        "heading": var("heading-color"),
        "primary": var("link"),
        "border": var("border"),
        "soft": var("bg-soft"),
        "font_head": var("font-family-headings"),
    }
    if "status" not in sections:
        return _Colours(**base, stat_scale=stat_scale)
    return _Colours(
        **base,
        stat_scale=stat_scale,
        pass_color=var("callout-tip-border"),
        pass_bg=var("callout-tip-bg"),
        fail_color=var("callout-caution-border"),
        fail_bg=var("callout-caution-bg"),
        warn_color=var("callout-warning-border"),
        warn_bg=var("callout-warning-bg"),
    )


def _stat_size(size: float, scale: float | None) -> str:
    """Return a big-stat font size, scaled when the caller scales figures."""
    if scale is None:
        return f"{size}em"
    return f"calc({size}em * {scale})"


def _components(c: _Colours, s: str) -> str:
    """The lead, accent, badge, card, stat, timeline and agenda rules."""
    bg, heading, primary = c.bg, c.heading, c.primary
    border, soft, font_head = c.border, c.soft, c.font_head
    stat, stat_4, stat_5 = (
        _stat_size(size, c.stat_scale) for size in (2.2, 1.8, 1.5)
    )
    return f"""
/* lead / accents */
{s}.lead {{ font-size: 1.15em; opacity: 0.9; }}
{s}.muted {{ opacity: 0.65; }}
{s}.accent {{ color: {primary}; }}
{s}.accent-bar, {s}hr.accent-bar {{
  height: 0.18em; width: 2.4em; border: none; border-radius: 2px;
  background: {primary}; margin: 0.35em 0;
}}
{s}.badge {{
  display: inline-block; padding: 0.08em 0.55em; border-radius: 999px;
  background: {primary}; color: {bg}; font-size: 0.62em; font-weight: 700;
  vertical-align: middle; font-family: {font_head};
}}

/* cards */
{s}.cards {{
  display: grid; gap: 0.7em; align-items: stretch;
  grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
}}
{s}.card {{
  background: {soft}; border: 1px solid {border};
  border-top: 4px solid {primary}; border-radius: 10px;
  padding: 0.55em 0.8em; text-align: left;
}}
{s}.card > :first-child {{ margin-top: 0; }}
{s}.card > :last-child {{ margin-bottom: 0; }}
{s}.card h1, {s}.card h2, {s}.card h3,
{s}.card h4, {s}.card h5 {{ color: {heading}; }}

/* big stats */
{s}.stats {{
  display: grid; gap: 1em; align-items: end; width: 100%;
  grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
}}
{s}.stat {{ text-align: center; min-width: 0; }}
{s}.stat p {{ margin: 0.1em 0; }}
{s}.stat strong {{
  display: block; font-size: {stat}; font-weight: 800; line-height: 1;
  color: {primary}; font-family: {font_head}; white-space: nowrap;
}}
{s}.stat .stat-label {{ display: block; font-size: 0.68em; opacity: 0.8; }}
/* shrink the figures as more stats share the row so they keep fitting */
{s}.stats:has(.stat:nth-child(4)) .stat strong {{ font-size: {stat_4}; }}
{s}.stats:has(.stat:nth-child(5)) .stat strong {{ font-size: {stat_5}; }}

/* timeline */
{s}.timeline ul {{
  list-style: none; margin: 0.3em 0; padding-left: 1.2em;
  border-left: 3px solid {primary};
}}
{s}.timeline li {{
  position: relative; margin: 0 0 0.55em; padding-left: 0.4em;
}}
{s}.timeline li::before {{
  content: ""; position: absolute; left: -1.58em; top: 0.32em;
  width: 0.62em; height: 0.62em; border-radius: 50%;
  background: {primary}; box-shadow: 0 0 0 3px {bg};
}}

/* agenda */
{s}.agenda ul {{ list-style: none; counter-reset: agenda; padding-left: 0; }}
{s}.agenda li {{
  counter-increment: agenda; position: relative;
  padding-left: 1.8em; margin: 0.4em 0;
}}
{s}.agenda li::before {{
  content: counter(agenda); position: absolute; left: 0; top: 0.05em;
  width: 1.25em; height: 1.25em; line-height: 1.25em; text-align: center;
  border-radius: 50%; background: {primary}; color: {bg};
  font-size: 0.7em; font-weight: 700; font-family: {font_head};
}}
"""


def _status(c: _Colours, s: str) -> str:
    """The status pill, verdict banner and checklist rules."""
    border, soft, font_head, primary = c.border, c.soft, c.font_head, c.primary
    pass_color, pass_bg = c.pass_color, c.pass_bg
    fail_color, fail_bg = c.fail_color, c.fail_bg
    warn_color, warn_bg = c.warn_color, c.warn_bg
    return f"""
/* status pills — override the base badge's accent background */
{s}.badge.pass {{ background: {pass_color}; }}
{s}.badge.fail {{ background: {fail_color}; }}
{s}.badge.warn {{ background: {warn_color}; }}

/* verdict — a headline banner stating a PASS/FAIL/WARN outcome */
{s}.verdict {{
  display: flex; align-items: center; gap: 0.6em;
  padding: 0.7em 1em; margin: 1em 0; border-radius: 8px;
  border-left: 4px solid {border}; background: {soft};
  font-weight: 700; font-family: {font_head};
}}
{s}.verdict > :first-child {{ margin-top: 0; }}
{s}.verdict > :last-child {{ margin-bottom: 0; }}
{s}.verdict.pass {{
  border-left-color: {pass_color}; background: {pass_bg}; color: {pass_color};
}}
{s}.verdict.fail {{
  border-left-color: {fail_color}; background: {fail_bg}; color: {fail_color};
}}
{s}.verdict.warn {{
  border-left-color: {warn_color}; background: {warn_bg}; color: {warn_color};
}}

/* checklist — a task list styled as a review punch list */
{s}.checklist ul.task-list,
{s}.checklist ul[class~="task-list"] {{
  list-style: none; padding-left: 0; margin: 0.5em 0;
}}
{s}.checklist li {{
  padding: 0.35em 0.2em 0.35em 1.9em; position: relative;
  border-bottom: 1px solid {border};
}}
{s}.checklist li:last-child {{ border-bottom: none; }}
{s}.checklist input[type="checkbox"] {{
  position: absolute; left: 0.1em; top: 0.62em; transform: scale(1.15);
  accent-color: {primary};
}}
"""


def _disclosure(c: _Colours, s: str) -> str:
    """The quiet disclosure note rules."""
    border, soft, fg = c.border, c.soft, c.fg
    return f"""
/* disclosure — a quiet, insertable note (e.g. an AI-use disclosure) */
{s}.disclosure {{
  margin: 0.8em 0; padding: 0.5em 0.85em;
  border-left: 3px solid {border}; border-radius: 6px;
  background: {soft}; color: {fg}; font-size: 0.82em; opacity: 0.85;
}}
{s}.disclosure > :first-child {{ margin-top: 0; }}
{s}.disclosure > :last-child {{ margin-bottom: 0; }}
"""


def _flow(c: _Colours, s: str) -> str:
    """The rules that keep figures, tables and equations in the column."""
    fg = c.fg
    return f"""
/* figures, tables, equations: never overflow the text column (2026-12-09) */
{s}img {{ max-width: 100%; height: auto; }}
{s}figure {{
  max-width: 100%; margin: 0.6em 0 0.9em;
  break-inside: avoid; page-break-inside: avoid;
}}
{s}figure img {{ max-width: 100%; height: auto; }}
{s}figure figcaption {{ font-size: 0.9em; color: {fg}; opacity: 0.85; }}
{s}.figure-group {{
  display: grid; gap: 0.55em 0.8em; align-items: start; width: 100%;
  grid-template-columns: repeat(auto-fit, minmax(0, 1fr));
  break-inside: avoid; page-break-inside: avoid;
}}
{s}.figure-group > figure, {s}.figure-group > p {{ margin: 0; min-width: 0; }}
{s}.figure-group .subcaption, {s}figure .subcaption {{
  display: block; font-size: 0.85em; opacity: 0.85; margin-top: 0.25em;
}}
{s}table {{ max-width: 100%; break-inside: auto; }}
/* A row never splits across pages: a long table breaks between rows and
   repeats its header. */
{s}thead {{ display: table-header-group; }}
{s}tr, {s}td, {s}th {{ break-inside: avoid; page-break-inside: avoid; }}
/* A word longer than its column breaks instead of leaving it. */
{s}p, {s}li, {s}dt, {s}dd, {s}td, {s}th, {s}blockquote, {s}figcaption,
{s}caption, {s}h1, {s}h2, {s}h3, {s}h4, {s}h5, {s}h6 {{
  overflow-wrap: break-word;
}}
{s}a, {s}p code, {s}li code {{ overflow-wrap: anywhere; }}
{s}pre {{ white-space: pre-wrap; overflow-wrap: anywhere; }}
{s}.table-wrap {{ max-width: 100%; }}
{s}pre, {s}code {{ max-width: 100%; }}
{s}.math, {s}.katex, {s}.katex-display {{ max-width: 100%; }}
{s}.katex-display {{ display: block; }}
/* A scroll box is a screen idea: in print Chromium would paint its
   scrollbar track and arrows beside every wide block. */
@media screen {{
  {s}.table-wrap {{ overflow-x: auto; }}
  {s}pre, {s}code {{ overflow-x: auto; }}
  {s}.math, {s}.katex, {s}.katex-display {{ overflow-x: auto; }}
}}
"""


_WRITERS = {
    "components": _components,
    "status": _status,
    "disclosure": _disclosure,
    "flow": _flow,
}


def design_css(
    css_vars: Mapping[str, str],
    theme_id: str,
    *,
    scope: str,
    sections: tuple[str, ...],
    stat_scale: float | None = None,
) -> str:
    """Return theme-driven component CSS, every selector prefixed by ``scope``.

    Args:
        css_vars: The active theme's variables; colours and fonts come
            from them.
        theme_id: The theme's id, named when a variable is missing.
        scope: Selector prefix, e.g. ``".reveal "`` for a deck or ``""`` for
            a document, so the same components style both targets.
        sections: The CSS sections to emit (see :data:`SECTIONS`); they are
            written in that order whatever the order given.
        stat_scale: The factor a deck applies to its big figures; ``None``
            leaves them at their plain size.

    Raises:
        ThemeDeclarationError: Naming the theme and the variable, when the
            theme leaves out a value the sections need.
        DesignBlockError: Naming the section, when one is not published.
    """
    colours = _colours(css_vars, theme_id, sections, stat_scale)
    return "".join(
        _WRITERS[name](colours, scope) for name in SECTIONS if name in sections
    )


def document_css(
    css_vars: Mapping[str, str],
    theme_id: str,
    *,
    sections: tuple[str, ...],
) -> str:
    """Theme ``:root`` vars + ``--epy-*`` aliases + component CSS.

    Used as the document's theme stylesheet so flowing documents pick up
    the same design components as the slide decks, and the diagram engines
    (which read ``--epy-*``) inherit the document palette.
    """
    aliases = _ALIASES + (_STATUS_ALIASES if "status" in sections else "")
    return (
        root_block(css_vars)
        + aliases
        + " }\n"
        + design_css(css_vars, theme_id, scope="", sections=sections)
    )
