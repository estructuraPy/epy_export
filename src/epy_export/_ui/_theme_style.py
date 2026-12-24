"""The typography and callout blocks of a stored suite theme.

A suite theme is a palette plus the epy_docs identity it carries. It may
also carry two optional blocks, so an editor that tunes the document and
not only the chrome loses nothing:

``typography``
    ``{"fonts": {"text", "code"[, "text_fallback", "code_fallback"]},
    "scales": {role: {"size": pt, "weight": css weight}},
    "heading_color": hex, "mark_color": hex}``; the scale roles are
    ``h1``..``h6``, ``text`` and ``caption``; the two colours are optional.

``callouts``
    ``{kind: {"bg": hex, "border": hex}}`` for the five callout kinds.

A file in any other shape (for example the nested ``palette`` of ``page``,
``code`` and ``colors`` that ``epy_papers`` once wrote) is refused by name,
never translated. Nothing here imports Qt.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

__all__ = [
    "CALLOUT_KINDS",
    "FONT_KEYS",
    "SCALE_ROLES",
    "ThemeError",
    "UserTheme",
    "contrast",
    "dump_theme",
    "hex_color",
    "identity_values",
    "mix",
    "override_css",
    "parse_callouts",
    "parse_typography",
]

SCALE_ROLES = ("h1", "h2", "h3", "h4", "h5", "h6", "text", "caption")
"""The type-scale roles a typography block declares."""

CALLOUT_KINDS = ("note", "tip", "warning", "important", "caution")
"""The callout kinds a callouts block declares."""

FONT_KEYS = ("text", "code")
"""The font families a typography block declares."""

MIN_SIZE_PT = 6.0
MAX_SIZE_PT = 96.0
"""The range of a type size an editor offers, in points."""

_HEX = re.compile(r"#?([0-9a-fA-F]{6})")
_NAMED_COLORS = ("heading_color", "mark_color")
_FALLBACK_KEYS = ("text_fallback", "code_fallback")


class ThemeError(ValueError):
    """A stored theme or a theme request is refused, by name."""


@dataclass(frozen=True)
class UserTheme:
    """One custom theme as stored: palette, identity and optional blocks."""

    id: str
    name: str
    palette: dict[str, str]
    document_layout: str
    typography: dict[str, Any] | None = None
    callouts: dict[str, dict[str, str]] | None = None


def hex_color(value: object, where: str) -> str:
    """Return ``value`` as lowercase ``#rrggbb``.

    Accepts ``#rrggbb`` or ``rrggbb``.

    Raises:
        ThemeError: Naming ``where``, when ``value`` is no colour.
    """
    if isinstance(value, str):
        match = _HEX.fullmatch(value.strip())
        if match:
            return f"#{match.group(1).lower()}"
    raise ThemeError(f"{where}: {value!r} is not a colour such as #1d5fd1")


def _rgb(color: str) -> tuple[int, int, int]:
    return (int(color[1:3], 16), int(color[3:5], 16), int(color[5:7], 16))


def mix(base: str, over: str, weight: float) -> str:
    """Return ``over`` laid on ``base`` at ``weight`` (0..1)."""
    low, high = _rgb(base), _rgb(over)
    blended = (
        round(a + (b - a) * weight) for a, b in zip(low, high, strict=True)
    )
    return "#{:02x}{:02x}{:02x}".format(*blended)


def contrast(color: str) -> str:
    """Return the readable ink (white or black) over ``color``.

    A value that is not six hex digits gets black: it is only ever the
    ink of a button whose colour is being typed.
    """
    if len(color.lstrip("#")) != 6:
        return "#000000"
    red, green, blue = (c / 255 for c in _rgb(color))
    luminance = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    return "#ffffff" if luminance < 0.45 else "#000000"


def _weight(value: object, where: str) -> int:
    try:
        weight = int(str(value))
    except ValueError:
        weight = 0
    if not 100 <= weight <= 900 or weight % 100:
        raise ThemeError(
            f"{where}: {value!r} is not a CSS weight (100, 200, ... 900)"
        )
    return weight


def _size(value: object, where: str) -> float:
    try:
        size = float(str(value))
    except ValueError:
        size = 0.0
    if not MIN_SIZE_PT <= size <= MAX_SIZE_PT:
        raise ThemeError(
            f"{where}: {value!r} is not a size between {MIN_SIZE_PT:g} and "
            f"{MAX_SIZE_PT:g} pt"
        )
    return size


def _mapping(value: object, where: str) -> Mapping[str, Any]:
    if not isinstance(value, Mapping):
        raise ThemeError(f"{where}: expected an object, found {value!r}")
    return value


def _require(
    block: Mapping[str, Any], keys: tuple[str, ...], where: str
) -> None:
    missing = [key for key in keys if key not in block]
    if missing:
        raise ThemeError(f"{where}: missing {', '.join(missing)}")


def parse_typography(raw: object, where: str) -> dict[str, Any]:
    """Validate a typography block and return it normalised.

    Raises:
        ThemeError: Naming ``where`` and the offending key, when a font,
            scale role, size, weight or colour is missing or invalid.
    """
    block = _mapping(raw, where)
    fonts = _mapping(block.get("fonts"), f"{where}.fonts")
    _require(fonts, FONT_KEYS, f"{where}.fonts")
    clean_fonts: dict[str, str] = {}
    for key in (*FONT_KEYS, *_FALLBACK_KEYS):
        if key not in fonts:
            continue
        text = str(fonts[key]).strip()
        if not text:
            raise ThemeError(f"{where}.fonts.{key}: empty")
        clean_fonts[key] = text
    scales = _mapping(block.get("scales"), f"{where}.scales")
    _require(scales, SCALE_ROLES, f"{where}.scales")
    clean_scales = {}
    for role in SCALE_ROLES:
        entry = _mapping(scales[role], f"{where}.scales.{role}")
        _require(entry, ("size", "weight"), f"{where}.scales.{role}")
        clean_scales[role] = {
            "size": _size(entry["size"], f"{where}.scales.{role}.size"),
            "weight": _weight(
                entry["weight"], f"{where}.scales.{role}.weight"
            ),
        }
    clean: dict[str, Any] = {"fonts": clean_fonts, "scales": clean_scales}
    for key in _NAMED_COLORS:
        if key in block:
            clean[key] = hex_color(block[key], f"{where}.{key}")
    return clean


def parse_callouts(raw: object, where: str) -> dict[str, dict[str, str]]:
    """Validate a callouts block and return it normalised.

    Accepts ``{kind: {"bg", "border"}}``.

    Raises:
        ThemeError: Naming ``where`` and the kind, when one is missing or a
            colour is invalid.
    """
    block = _mapping(raw, where)
    _require(block, CALLOUT_KINDS, where)
    clean: dict[str, dict[str, str]] = {}
    for kind in CALLOUT_KINDS:
        entry = _mapping(block[kind], f"{where}.{kind}")
        _require(entry, ("bg", "border"), f"{where}.{kind}")
        clean[kind] = {
            "bg": hex_color(entry["bg"], f"{where}.{kind}.bg"),
            "border": hex_color(entry["border"], f"{where}.{kind}.border"),
        }
    return clean


def _stack(family: str, fallback: str | None, role_var: str) -> str:
    return f'"{family}", {fallback or f"var({role_var})"}'


def override_css(theme: UserTheme) -> str:
    """Return the stylesheet block a theme's optional blocks add.

    A theme with a typography block is a document theme: besides the type
    scale and the fonts it paints the page, the ink, links, code and rules
    from its palette. A theme with a callouts block recolours the five
    callout kinds. A theme with neither adds nothing (``""``).
    """
    rules: list[str] = []
    typography = theme.typography
    if typography is not None:
        fonts, scales, palette = (
            typography["fonts"],
            typography["scales"],
            theme.palette,
        )
        text = _stack(
            fonts["text"], fonts.get("text_fallback"), "--epy-font-body"
        )
        code = _stack(
            fonts["code"], fonts.get("code_fallback"), "--epy-font-code"
        )
        body, caption = scales["text"], scales["caption"]
        rules.append(f"html, body {{ background: {palette['surface']}; }}")
        rules.append(
            f"body {{ font-family: {text}; font-size: {body['size']:g}pt; "
            f"font-weight: {body['weight']}; color: {palette['text']}; }}"
        )
        rules.append(
            f"figcaption, caption {{ font-size: {caption['size']:g}pt; "
            f"font-weight: {caption['weight']}; color: {palette['muted']}; }}"
        )
        rules.append(
            f"pre, code, kbd, samp {{ font-family: {code}; "
            f"background: {palette['surface_alt']}; "
            f"color: {palette['text']}; }}"
        )
        rules.append(f"a, a:visited {{ color: {palette['accent']}; }}")
        rules.append(f"th, td {{ border-color: {palette['border']}; }}")
        heading_color = typography.get("heading_color")
        for level in ("h1", "h2", "h3", "h4", "h5", "h6"):
            color = f" color: {heading_color};" if heading_color else ""
            rules.append(
                f"{level} {{ font-family: {text}; "
                f"font-size: {scales[level]['size']:g}pt; "
                f"font-weight: {scales[level]['weight']};{color} }}"
            )
        if "mark_color" in typography:
            rules.append(f"mark {{ background: {typography['mark_color']}; }}")
    if theme.callouts is not None:
        for kind in CALLOUT_KINDS:
            colors = theme.callouts[kind]
            rules.append(
                f".callout-{kind} {{ border-color: {colors['border']}; "
                f"background: {colors['bg']}; }}"
            )
            rules.append(
                f".callout-{kind} .callout-title "
                f"{{ color: {colors['border']}; }}"
            )
    if not rules:
        return ""
    return "/* user theme overrides */\n" + "\n".join(rules) + "\n"


_VAR = re.compile(r"--epy-([a-z0-9-]+):\s*([^;]+);")
_CALLOUT_TITLE = re.compile(
    r"\.callout-(\w+) \.callout-title \{\s*color:\s*(#[0-9A-Fa-f]{6})"
)
_CALLOUT_TINT = re.compile(
    r"\.callout-(\w+) \{[^}]*?color-mix\(in srgb, #[0-9A-Fa-f]{6} "
    r"(\d+(?:\.\d+)?)%"
)


def identity_values(
    css: str,
) -> tuple[dict[str, Any], dict[str, dict[str, str]]]:
    """Read an identity's stylesheet into editor defaults.

    The typography and callout blocks an editor starts from are the ones
    the identity itself sets, read from its own stylesheet (``css`` is
    ``identity_css(id)``). The identity declares ``h1``..``h4``; ``h5`` and
    ``h6`` start at ``h4``.

    Raises:
        ThemeError: Naming the missing variable or callout kind, when the
            stylesheet does not declare what the editor needs.
    """
    variables = dict(_VAR.findall(css))

    def need(name: str) -> str:
        if name not in variables:
            raise ThemeError(
                f"the identity stylesheet declares no --epy-{name}"
            )
        return variables[name].strip().strip('"')

    weight = int(need("weight-heading"))
    sizes = {
        "h1": need("size-h1"),
        "h2": need("size-h2"),
        "h3": need("size-h3"),
        "h4": need("size-h4"),
        "text": need("size-body"),
        "caption": need("size-caption"),
    }
    sizes["h5"] = sizes["h6"] = sizes["h4"]
    scales = {
        role: {
            "size": float(sizes[role].removesuffix("pt")),
            "weight": int(need("weight-body"))
            if role in ("text", "caption")
            else weight,
        }
        for role in SCALE_ROLES
    }
    typography = {
        "fonts": {"text": need("font-body"), "code": need("font-code")},
        "scales": scales,
        "heading_color": need("h1").lower(),
        "mark_color": need("accent").lower(),
    }
    page = need("page").lower()
    borders = {
        kind: color.lower() for kind, color in _CALLOUT_TITLE.findall(css)
    }
    tints = {
        kind: float(alpha) / 100 for kind, alpha in _CALLOUT_TINT.findall(css)
    }
    callouts: dict[str, dict[str, str]] = {}
    for kind in CALLOUT_KINDS:
        if kind not in borders:
            raise ThemeError(
                f"the identity stylesheet declares no .callout-{kind}"
            )
        # A label-style identity tints nothing: the background is the page.
        callouts[kind] = {
            "bg": mix(page, borders[kind], tints.get(kind, 0.0)),
            "border": borders[kind],
        }
    return typography, callouts


def dump_theme(payload: Mapping[str, Any]) -> str:
    """Serialise a stored theme with every leaf object on one line."""
    from epy_kepygit.epy_suite_connect import dumps_epyson  # noqa: PLC0415

    return dumps_epyson(dict(payload))
