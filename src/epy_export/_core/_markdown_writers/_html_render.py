"""The HTML writer: tokens in, the markup Pandoc's HTML5 writer gives out.

The rules registered here make the output of markdown-it match what the
document style sheets were written against: figures with captions,
``span.math`` for MathJax, highlighted code with per-line anchors,
Pandoc's footnote section, citation spans and the ``csl-*`` bibliography
containers.
"""

from __future__ import annotations

import html
import re
from collections.abc import Sequence

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.token import Token
from markdown_it.utils import EnvType, OptionsDict

from epy_export._core._markdown_writers._cite_formatter import (
    BibliographyRow,
    Run,
)
from epy_export._core._markdown_writers._html_attrs import parse_attrs
from epy_export._core._markdown_writers._html_highlight import (
    highlight_lines,
    language_known,
)

__all__ = ["install", "runs_html"]

_PLAIN_PIXELS = re.compile(r"^\d+(?:\.\d+)?(?:px)?$")
_PERCENT = re.compile(r"^(\d+(?:\.\d+)?)%$")
_RESERVED = {"src", "alt", "title", "width", "height"}
_BREAK_AFTER = re.compile(r"[_.,\[]")


def _esc(text: str) -> str:
    return html.escape(text, quote=False)


def _attr(name: str, value: str) -> str:
    return f' {name}="{html.escape(value, quote=True)}"'


def runs_html(runs: Sequence[Run]) -> str:
    """Return ``runs`` as inline HTML."""
    out: list[str] = []
    for run in runs:
        text = _esc(run.text)
        if run.italic:
            text = f"<em>{text}</em>"
        if run.bold:
            text = f"<strong>{text}</strong>"
        if run.sup:
            text = f"<sup>{text}</sup>"
        if run.href:
            text = f"<a{_attr('href', run.href)}>{text}</a>"
        out.append(text)
    return "".join(out)


def _dimension(name: str, value: str) -> tuple[str, str]:
    """Return ``(attribute, style)`` for a ``width`` or ``height``."""
    if _PLAIN_PIXELS.match(value):
        return f' {name}="{value.removesuffix("px")}"', ""
    percent = _PERCENT.match(value)
    if percent is not None:
        return "", f"{name}:{float(percent.group(1))}%"
    return "", f"{name}:{value}"


def _image_tag(
    renderer: RendererHTML,
    token: Token,
    options: OptionsDict,
    env: EnvType,
    *,
    skip_id: bool = False,
) -> str:
    alt = renderer.renderInlineAsText(token.children or [], options, env)
    attrs = token.attrs
    parts = [_attr("src", str(attrs.get("src", "")))]
    style: list[str] = []
    for name in ("width", "height"):
        if name in attrs:
            plain, css = _dimension(name, str(attrs[name]))
            parts.append(plain)
            if css:
                style.append(css)
    if style:
        parts.append(_attr("style", ";".join(style)))
    parts.append(_attr("alt", alt))
    if attrs.get("title"):
        parts.append(_attr("title", str(attrs["title"])))
    for key, value in attrs.items():
        if key in _RESERVED or (skip_id and key == "id"):
            continue
        parts.append(_attr(key, str(value)))
    return f"<img{''.join(parts)} />"


def _image(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return _image_tag(self, tokens[idx], options, env)


def _figure(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    image = (token.children or [])[0]
    attrs = "".join(_attr(k, str(v)) for k, v in token.attrs.items())
    caption = self.renderInline(image.children or [], options, env)
    img = _image_tag(self, image, options, env)
    return (
        f"<figure{attrs}>\n{img}\n"
        f'<figcaption aria-hidden="true">{caption}</figcaption>\n'
        "</figure>\n"
    )


def _math_inline(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    body = _esc(tokens[idx].content)
    return f'<span class="math inline">\\({body}\\)</span>'


def _math_display(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return (
        f'<span class="math display">\\[{_esc(tokens[idx].content)}\\]</span>'
    )


def _cite(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    keys = " ".join(str(i["key"]) for i in token.meta["items"])
    body = (
        runs_html(token.meta["runs"])
        if "runs" in token.meta
        else _esc(token.content)
    )
    return f'<span class="citation"{_attr("data-cites", keys)}>{body}</span>'


def _fence(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    info = token.info.strip()
    classes: tuple[str, ...]
    if info.startswith("{") and info.endswith("}"):
        attrs = parse_attrs(info[1:-1])
        if attrs is not None and attrs.raw_format:
            return token.content if attrs.raw_format == "html" else ""
        classes = attrs.classes if attrs is not None else ()
    else:
        classes = tuple(info.split()[:1])
    language = classes[0] if classes else ""
    if language and language_known(language):
        number = env.get("_code_blocks", 0) + 1
        env["_code_blocks"] = number
        ident = f"cb{number}"
        css = " ".join(("sourceCode", *classes))
        lines = highlight_lines(token.content, language, ident)
        return (
            f'<div class="sourceCode" id="{ident}">'
            f'<pre class="{css}"><code class="sourceCode {language}">'
            f"{lines}</code></pre></div>\n"
        )
    cls = f' class="{" ".join(classes)}"' if classes else ""
    return f"<pre{cls}><code>{_esc(token.content)}</code></pre>\n"


def _breakable(escaped: str) -> str:
    """Offer a line break after ``_``, ``.``, ``,`` and ``[`` of a code span.

    An inline code span has no spaces, so a long one would otherwise move to
    the next line whole (leaving a justified line gapped) or be cut in the
    middle of a word. These are the only places it may break.
    """
    return _BREAK_AFTER.sub(lambda found: found.group(0) + "<wbr>", escaped)


def _code_inline(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    raw = token.meta.get("raw") if token.meta else None
    if raw is not None:
        return token.content if raw == "html" else ""
    return (
        f"<code{self.renderAttrs(token)}>{_breakable(_esc(token.content))}"
        "</code>"
    )


def _link_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    if token.markup in {"linkify", "autolink"}:
        token.attrs["class"] = "uri"
    return self.renderToken(tokens, idx, options, env)


def _ordered_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    start = token.attrs.pop("start", None)
    token.attrs["type"] = "1"
    if start is not None and int(start) != 1:
        token.attrs["start"] = start
    return self.renderToken(tokens, idx, options, env)


def _item_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    if token.meta and "task" in token.meta:
        checked = ' checked=""' if token.meta["task"] else ""
        return f'<li><label><input type="checkbox"{checked} />'
    return self.renderToken(tokens, idx, options, env)


def _item_close(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    if tokens[idx].meta and "task" in tokens[idx].meta:
        return "</label></li>\n"
    return self.renderToken(tokens, idx, options, env)


def _cell_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    style = str(token.attrs.get("style", ""))
    if style.startswith("text-align:"):
        token.attrs["style"] = f"text-align: {style[11:]};"
    return self.renderToken(tokens, idx, options, env)


def _table_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    token = tokens[idx]
    widths = token.meta.get("widths") if token.meta else None
    if not widths:
        return self.renderToken(tokens, idx, options, env)
    columns = 72
    shares = [int(w * 100 / columns) for w in widths]
    total = sum(shares)
    cols = "\n".join(f'<col style="width: {s}%" />' for s in shares)
    return (
        f'<table style="width:{total}%;">\n<colgroup>\n{cols}\n</colgroup>\n'
    )


def _bibliography(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    meta = tokens[idx].meta
    rows: Sequence[BibliographyRow] = meta["rows"]
    entries: list[str] = []
    for row in rows:
        body = runs_html(row.runs)
        if meta["numeric"]:
            body = (
                f'<div class="csl-left-margin">{_esc(row.label)} </div>'
                f'<div class="csl-right-inline">{body}</div>'
            )
        entries.append(
            f'<div id="ref-{html.escape(row.key)}" class="csl-entry" '
            f'role="listitem">{body}</div>'
        )
    inner = "\n".join(entries) + "\n"
    if meta.get("inside"):
        return inner
    hang = " hanging-indent" if meta["hanging"] else ""
    return (
        f'<div id="refs" class="references csl-bib-body{hang}" '
        f'data-entry-spacing="0" role="list">\n{inner}</div>\n'
    )


def _footnote_ref(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    meta = tokens[idx].meta
    number = meta["id"] + 1
    sub = meta.get("subId", 0)
    ref = f"fnref{number}" + (f"-{sub}" if sub else "")
    return (
        f'<a href="#fn{number}" class="footnote-ref" id="{ref}" '
        f'role="doc-noteref"><sup>{number}</sup></a>'
    )


def _footnote_block_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return (
        '<section id="footnotes" class="footnotes footnotes-end-of-document" '
        'role="doc-endnotes">\n<hr />\n<ol>\n'
    )


def _footnote_block_close(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return "</ol>\n</section>\n"


def _footnote_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return f'<li id="fn{tokens[idx].meta["id"] + 1}">'


def _footnote_close(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return "</li>\n"


def _footnote_anchor(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    meta = tokens[idx].meta
    number = meta["id"] + 1
    sub = meta.get("subId", 0)
    ref = f"fnref{number}" + (f"-{sub}" if sub else "")
    return f'<a href="#{ref}" class="footnote-back" role="doc-backlink">↩︎</a>'


def _strike_open(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return "<del>"


def _strike_close(
    self: RendererHTML,
    tokens: Sequence[Token],
    idx: int,
    options: OptionsDict,
    env: EnvType,
) -> str:
    return "</del>"


def install(md: MarkdownIt) -> None:
    """Register the render rules on ``md``."""
    rules = {
        "s_open": _strike_open,
        "s_close": _strike_close,
        "image": _image,
        "figure": _figure,
        "math_inline": _math_inline,
        "math_display": _math_display,
        "cite": _cite,
        "fence": _fence,
        "code_inline": _code_inline,
        "link_open": _link_open,
        "ordered_list_open": _ordered_open,
        "list_item_open": _item_open,
        "list_item_close": _item_close,
        "th_open": _cell_open,
        "td_open": _cell_open,
        "table_open": _table_open,
        "bibliography": _bibliography,
        "footnote_ref": _footnote_ref,
        "footnote_block_open": _footnote_block_open,
        "footnote_block_close": _footnote_block_close,
        "footnote_open": _footnote_open,
        "footnote_close": _footnote_close,
        "footnote_anchor": _footnote_anchor,
    }
    for name, rule in rules.items():
        md.add_render_rule(name, rule)
