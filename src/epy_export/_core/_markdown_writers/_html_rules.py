"""Core rules: what happens to the token stream between parse and render.

Each rule here turns a Pandoc idiom that markdown-it leaves as plain
text into tokens, so that the HTML renderer and the Word writer read the
same structure:

* heading attributes (``# Title {#sec-a .unnumbered}``) and automatic
  heading ids;
* table captions (``: Caption``) moved into their table;
* task-list items;
* attribute blocks after links, images and inline code;
* smart dashes and ellipses;
* a lone image in a paragraph becomes a figure;
* citations, resolved against a bibliography;
* ``--section-divs``.
"""

from __future__ import annotations

import re
from collections.abc import Callable

from markdown_it import MarkdownIt
from markdown_it.rules_core import StateCore
from markdown_it.token import Token

from epy_export._core._markdown_writers._cite_formatter import (
    Bibliography,
    CitationItem,
    runs_text,
)
from epy_export._core._markdown_writers._html_attrs import (
    parse_attrs,
    split_trailing_attrs,
)

__all__ = ["install"]

_TASK = re.compile(r"^\[( |x|X)\]\s+")
_TRAILING_ATTR_TEXT = re.compile(r"^\{([^{}]*)\}")
_LEAD_COLON = re.compile(r"^:[ \t]+")
_ID_DROP = re.compile(r"[^\w\s.-]", re.UNICODE)


def _inline_text(token: Token) -> str:
    """Plain text of an inline token (code and text, no markup)."""
    out: list[str] = []
    for child in token.children or []:
        if child.type in {"text", "code_inline", "math_inline"}:
            out.append(child.content)
        elif child.type in {"softbreak", "hardbreak"}:
            out.append(" ")
    return "".join(out)


def auto_id(text: str) -> str:
    """Return Pandoc's automatic identifier for a heading's text."""
    text = _ID_DROP.sub("", text.lower()).strip()
    text = re.sub(r"\s+", "-", text)
    text = re.sub(r"^[^a-zÀ-￿]+", "", text)
    return text or "section"


# -- before the inline pass ------------------------------------------------


def _heading_attrs(state: StateCore) -> None:
    for index, token in enumerate(state.tokens):
        if token.type != "heading_open":
            continue
        inline = state.tokens[index + 1]
        text, attrs = split_trailing_attrs(inline.content)
        if attrs is None:
            continue
        inline.content = text.rstrip()
        token.attrs = attrs.as_token_attrs()


def _table_captions(state: StateCore) -> None:
    tokens = state.tokens
    index = 0
    while index < len(tokens):
        token = tokens[index]
        if token.type != "paragraph_open":
            index += 1
            continue
        inline = tokens[index + 1]
        lead = _LEAD_COLON.match(inline.content)
        after_table = index > 0 and tokens[index - 1].type == "table_close"
        before_table = (
            index + 3 < len(tokens) and tokens[index + 3].type == "table_open"
        )
        if lead is None or not (after_table or before_table):
            index += 1
            continue
        inline.content = inline.content[lead.end() :]
        paragraph = tokens[index : index + 3]
        del tokens[index : index + 3]
        opened = Token("caption_open", "caption", 1)
        opened.block = True
        closing = Token("caption_close", "caption", -1)
        closing.block = True
        group = [opened, paragraph[1], closing]
        if after_table:
            start = index - 1
            while tokens[start].type != "table_open":
                start -= 1
            tokens[start + 1 : start + 1] = group
        else:
            tokens[index + 1 : index + 1] = group
        index += 1


def _task_lists(state: StateCore) -> None:
    tokens = state.tokens
    lists: list[Token] = []
    items: list[Token] = []
    for index, token in enumerate(tokens):
        if token.type.endswith("_list_open"):
            lists.append(token)
        elif token.type.endswith("_list_close"):
            lists.pop()
        elif token.type == "list_item_open":
            items.append(token)
            # An item is always followed by its close and the list's close,
            # so ``index + 2`` exists even for an empty item.
            inline = tokens[index + 2]
            match = (
                _TASK.match(inline.content)
                if tokens[index + 1].type == "paragraph_open"
                else None
            )
            if match is not None:
                inline.content = inline.content[match.end() :]
                token.meta = {"task": match.group(1) != " "}
                lists[-1].attrs["class"] = "task-list"
        elif token.type == "list_item_close":
            opened = items.pop()
            if opened.meta and "task" in opened.meta:
                token.meta = {"task": opened.meta["task"]}


# -- after the inline pass ---------------------------------------------------


def _inline_attrs(state: StateCore) -> None:
    """Attach ``{...}`` blocks that follow links, images and code."""
    for block in state.tokens:
        if block.type != "inline" or not block.children:
            continue
        children = block.children
        link_stack: list[Token] = []
        for index, child in enumerate(children):
            if child.type == "link_open":
                link_stack.append(child)
                continue
            if child.type == "link_close":
                owner: Token | None = link_stack.pop() if link_stack else None
            elif child.type in {"image", "code_inline"}:
                owner = child
            else:
                continue
            if owner is None or index + 1 >= len(children):
                continue
            following = children[index + 1]
            if following.type != "text":
                continue
            match = _TRAILING_ATTR_TEXT.match(following.content)
            if match is None:
                continue
            attrs = parse_attrs(match.group(1))
            if attrs is None:
                continue
            following.content = following.content[match.end() :]
            if attrs.raw_format:
                owner.meta = {"raw": attrs.raw_format}
                continue
            for key, value in attrs.as_token_attrs().items():
                owner.attrs[key] = value


def _smart(state: StateCore) -> None:
    """Dashes and ellipses; quotes are markdown-it's own ``smartquotes``."""
    for block in state.tokens:
        if block.type != "inline" or not block.children:
            continue
        for child in block.children:
            if child.type == "text":
                child.content = (
                    child.content.replace("---", "—")
                    .replace("--", "–")
                    .replace("...", "…")
                )


def _figures(state: StateCore) -> None:
    tokens = state.tokens
    index = 0
    while index + 2 < len(tokens):
        if (
            tokens[index].type == "paragraph_open"
            and tokens[index + 1].type == "inline"
            and tokens[index + 2].type == "paragraph_close"
        ):
            children = tokens[index + 1].children or []
            kids = [
                c
                for c in children
                if not (c.type == "text" and not c.content.strip())
            ]
            if (
                len(kids) == 1
                and kids[0].type == "image"
                and kids[0].content.strip()
            ):
                image = kids[0]
                figure = Token("figure", "figure", 0)
                figure.block = True
                figure.children = [image]
                ident = image.attrs.pop("id", None)
                if ident is not None:
                    figure.attrs["id"] = ident
                figure.content = image.content
                tokens[index : index + 3] = [figure]
        index += 1


def _citations(
    bibliography: Bibliography | None,
) -> Callable[[StateCore], None]:
    """Build the rule that resolves citations against ``bibliography``."""

    def run(state: StateCore) -> None:
        cites = [
            child
            for block in state.tokens
            if block.type == "inline"
            for child in block.children or []
            if child.type == "cite"
        ]
        if bibliography is None:
            return
        for cite in cites:
            bibliography.register(
                str(item["key"]) for item in cite.meta["items"]
            )
        for cite in cites:
            items = [
                CitationItem(
                    str(item["key"]),
                    str(item["prefix"]),
                    str(item["suffix"]),
                    bool(item["suppress"]),
                )
                for item in cite.meta["items"]
            ]
            runs = bibliography.cite(items, in_text=cite.meta["in_text"])
            cite.meta = {**cite.meta, "runs": runs, "text": runs_text(runs)}
        rows = bibliography.rows()
        if not rows:
            return
        holder = Token("bibliography", "", 0)
        holder.block = True
        holder.meta = {
            "rows": rows,
            "hanging": bibliography.hanging,
            "numeric": bibliography.kind == "numeric",
        }
        tokens = state.tokens
        refs = next(
            (
                i
                for i, t in enumerate(tokens)
                if t.type == "div_open" and t.attrs.get("id") == "refs"
            ),
            None,
        )
        if refs is not None:
            end = refs
            depth = tokens[end].nesting
            while depth:
                end += 1
                depth += tokens[end].nesting
            holder.meta["inside"] = True
            tokens.insert(end, holder)
            return
        for index, token in enumerate(tokens):
            if token.type == "footnote_block_open":
                tokens.insert(index, holder)
                return
        tokens.append(holder)

    return run


def _heading_ids(state: StateCore) -> None:
    taken: set[str] = {
        str(t.attrs["id"]) for t in state.tokens if "id" in t.attrs
    }
    for index, token in enumerate(state.tokens):
        if token.type != "heading_open" or "id" in token.attrs:
            continue
        base = auto_id(_inline_text(state.tokens[index + 1]))
        candidate = base
        count = 0
        while candidate in taken:
            count += 1
            candidate = f"{base}-{count}"
        taken.add(candidate)
        token.attrs["id"] = candidate


def _html(content: str) -> Token:
    token = Token("html_block", "", 0)
    token.block = True
    token.content = content
    return token


def _sections(state: StateCore) -> None:
    """Wrap every heading and what follows it in a ``<section>``."""
    out: list[Token] = []
    stack: list[int] = []
    depth = 0
    index = 0
    tokens = state.tokens
    while index < len(tokens):
        token = tokens[index]
        if token.type == "footnote_block_open":
            out.extend(_html("</section>\n") for _ in stack)
            stack.clear()
        if depth == 0 and token.type == "heading_open":
            level = int(token.tag[1])
            while stack and stack[-1] >= level:
                stack.pop()
                out.append(_html("</section>\n"))
            ident = token.attrs.pop("id", "")
            classes = f"level{level}"
            if "class" in token.attrs:
                classes += " " + str(token.attrs["class"])
            head = f'<section id="{ident}" class="{classes}">\n'
            out.append(_html(head))
            stack.append(level)
        depth += token.nesting
        out.append(token)
        index += 1
    out.extend(_html("</section>\n") for _ in stack)
    state.tokens = out


def install(
    md: MarkdownIt, bibliography: Bibliography | None, *, section_divs: bool
) -> None:
    """Register the core rules on ``md``.

    Args:
        md: The parser.
        bibliography: Where citations are resolved, or ``None``.
        section_divs: Wrap headings in ``<section>`` elements.
    """
    ruler = md.core.ruler
    ruler.after("block", "pandoc_heading_attrs", _heading_attrs)
    ruler.after(
        "pandoc_heading_attrs", "pandoc_table_captions", _table_captions
    )
    ruler.after("pandoc_table_captions", "pandoc_task_lists", _task_lists)
    ruler.push("pandoc_inline_attrs", _inline_attrs)
    ruler.push("pandoc_smart", _smart)
    ruler.push("pandoc_figures", _figures)
    ruler.push("pandoc_citations", _citations(bibliography))
    ruler.push("pandoc_heading_ids", _heading_ids)
    if section_divs:
        ruler.push("pandoc_sections", _sections)
