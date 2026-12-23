"""The whole stylesheet: faces, roles, links, background and no dead keys."""

from __future__ import annotations

import re
from collections.abc import Mapping
from types import SimpleNamespace
from typing import Any

import pytest

from epy_export._core._styles import (
    StyleSheet,
    compile_style,
    consumed_paths,
    resolve_style_fonts,
)
from epy_export._core._styles._css import num
from epy_export._core._styles._door import door

from ._support import (
    LAYOUT_IDS,
    declared,
    edited,
    parse_css,
    variables,
)

GENERIC = re.compile(r"sans-serif|serif|monospace|Calibri|Arial(?! Narrow)")
ROLE_FAMILY = re.compile(r"var\(--epy-font-([\w-]+)\)")


def _hex(rgb: list[int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*rgb)


def _compile(layout: Mapping[str, Any], fonts: Any, factor: float = 1.0):
    return compile_style(layout, type_scale_factor=factor, fonts=fonts)


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_every_family_has_a_face_and_no_generic_family_is_named(
    layout_id: str, sheets: Mapping[str, StyleSheet]
) -> None:
    sheet = sheets[layout_id]
    root = variables(sheet.css)
    faced = {f.family for f in sheet.faces}
    named = {
        value.strip('"')
        for key, value in root.items()
        if key.startswith("--epy-font-")
    }

    assert named
    assert named <= faced
    assert not GENERIC.search(sheet.css.replace("Arial Narrow", ""))
    for _selector, declarations in parse_css(sheet.css):
        family = declarations.get("font-family")
        if family is not None and family.startswith("var("):
            match = ROLE_FAMILY.fullmatch(family)
            assert match is not None
            assert f"--epy-font-{match.group(1)}" in root


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_one_face_block_per_style_of_each_family(
    layout_id: str, sheets: Mapping[str, StyleSheet]
) -> None:
    sheet = sheets[layout_id]

    blocks = [d for s, d in parse_css(sheet.css) if s == "@font-face"]

    assert len(blocks) == len(sheet.faces)
    keys = [
        (b["font-family"], b["font-weight"], b["font-style"]) for b in blocks
    ]
    assert len(keys) == len(set(keys))


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_roles_carry_the_palette_as_hex(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    palette = layouts[layout_id]["palette"]
    root = variables(sheets[layout_id].css)

    for role, value in palette.items():
        if role == "series":
            for index, colour in enumerate(value):
                assert root[f"--epy-series-{index}"] == _hex(colour)
        else:
            assert root[f"--epy-{role.replace('_', '-')}"] == _hex(value)


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_links_use_the_link_role_and_the_page_has_its_background(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    css = sheets[layout_id].css
    palette = layouts[layout_id]["palette"]

    assert declared(css, "a, a:visited") == {
        "color": "var(--epy-link)",
        "text-decoration": "none",
    }
    assert variables(css)["--epy-link"] == _hex(palette["link"])
    assert declared(css, "@page") == {"background": _hex(palette["page"])}
    assert declared(css, "html, body") == {"background": "var(--epy-page)"}


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_body_takes_size_leading_alignment_and_ink_from_the_layout(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    body = layouts[layout_id]["type_scale"]["body"]
    css = sheets[layout_id].css
    root = variables(css)

    assert root["--epy-size-body"] == f"{num(body['size_pt'])}pt"
    assert root["--epy-leading-body"] == num(body["leading"])
    got = declared(css, "body")
    got.pop("counter-reset", None)
    assert got == {
        "font-family": "var(--epy-font-body)",
        "font-weight": "var(--epy-weight-body)",
        "font-variant-numeric": "var(--epy-numeric-body, normal)",
        "font-size": "var(--epy-size-body)",
        "line-height": "var(--epy-leading-body)",
        "color": "var(--epy-ink)",
        "text-align": body["align"],
        **(
            {"text-align-last": "start"}
            if body["align"] == "justify"
            else {}
        ),
    }


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_a_justified_body_sets_paragraphs_with_inline_code_ragged(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    """A code span does not break, so its line would stretch its gaps."""
    justified = layouts[layout_id]["type_scale"]["body"]["align"] == "justify"
    rules = dict(parse_css(sheets[layout_id].css))
    ragged = rules.get("p:has(code), li:has(code)")

    assert (
        (ragged == {"text-align": "left"}) if justified else (ragged is None)
    )


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_font_roles_name_the_catalog_families_and_weights(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
    sheets: Mapping[str, StyleSheet],
) -> None:
    root = variables(sheets[layout_id].css)
    spec = layouts[layout_id]["fonts"]

    for role, font in fonts[layout_id].roles.items():
        key = role.replace("_", "-")
        assert root[f"--epy-font-{key}"] == f'"{font.family}"'
        assert root[f"--epy-weight-{key}"] == str(
            {"regular": 400, "bold": 700}[spec[role]["weight"]]
        )
        tabular = spec[role].get("figures") == "tabular"
        assert (f"--epy-numeric-{key}" in root) is tabular
    companion = fonts[layout_id].companion
    assert ("--epy-font-companion" in root) is (companion is not None)
    assert (declared(sheets[layout_id].css, ".epy-companion") != {}) is (
        companion is not None
    )


def test_the_code_role_paints_the_code_fill_and_ink(
    sheets: Mapping[str, StyleSheet],
) -> None:
    got = declared(sheets["technical"].css, "pre, code, kbd, samp")

    assert got["background"] == "var(--epy-code-fill)"
    assert got["color"] == "var(--epy-code-ink)"
    assert got["font-family"] == "var(--epy-font-code)"


def test_the_handwritten_companion_has_its_own_family_variable(
    fonts: Mapping[str, Any], sheets: Mapping[str, StyleSheet]
) -> None:
    css = sheets["handwritten"].css

    assert variables(css)["--epy-font-companion"] == (
        f'"{fonts["handwritten"].companion.family}"'
    )
    assert declared(css, ".epy-companion") == {
        "font-family": "var(--epy-font-companion)"
    }
    # The handwriting and its companion each publish a regular file only:
    # every other style is declared with it, never synthesised.
    assert sheets["handwritten"].reused == (
        (sheets["handwritten"].reused[0][0], "bold"),
        (sheets["handwritten"].reused[0][0], "italic"),
        (sheets["handwritten"].reused[0][0], "bold_italic"),
        ("font_mansalva", "bold"),
        ("font_mansalva", "italic"),
        ("font_mansalva", "bold_italic"),
    )


@pytest.mark.parametrize("factor", [1.0, 24 / 11])
@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_factor_scales_every_size_in_the_sheet(
    layout_id: str,
    factor: float,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    sheet = _compile(layouts[layout_id], fonts[layout_id], factor)

    root = variables(sheet.css)
    for role, spec in layouts[layout_id]["type_scale"].items():
        key = role.replace("_", "-")
        assert (
            root[f"--epy-size-{key}"] == f"{num(spec['size_pt'] * factor)}pt"
        )


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_what_the_translation_read_is_what_the_registry_says(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    assert sheets[layout_id].consumed == consumed_paths(layouts[layout_id])


@pytest.mark.parametrize("factor", [0, -1.0])
def test_a_factor_that_is_not_positive_is_refused(
    factor: float,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    with pytest.raises(door().LayoutError, match="type_scale_factor"):
        _compile(layouts["corporate"], fonts["corporate"], factor)


def test_fonts_resolved_for_another_layout_are_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    with pytest.raises(
        door().LayoutError, match="resolved for layout 'minimal'"
    ):
        _compile(layouts["corporate"], fonts["minimal"])


def test_a_font_that_is_not_the_resolved_one_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(
        layouts["corporate"], {"fonts.body.asset_id": "font_roboto"}
    )

    with pytest.raises(door().LayoutError, match="fonts.body.asset_id"):
        _compile(layout, fonts["corporate"])


def test_a_companion_the_layout_declares_but_the_fonts_lack_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    # Every published layout now declares ``fonts.missing_glyphs``, so the
    # disagreement is built on the fonts side: the same fonts, no companion.
    resolved = SimpleNamespace(
        layout_id=fonts["corporate"].layout_id,
        roles=fonts["corporate"].roles,
        companion=None,
    )

    with pytest.raises(door().LayoutError, match="companion font"):
        _compile(layouts["corporate"], resolved)


def test_a_companion_the_fonts_carry_but_the_layout_drops_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["handwritten"], drop=["fonts.missing_glyphs"])

    with pytest.raises(door().LayoutError, match="companion font"):
        _compile(layout, fonts["handwritten"])


def test_an_unsupported_missing_glyph_policy_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(
        layouts["handwritten"], {"fonts.missing_glyphs.policy": "drop"}
    )

    with pytest.raises(
        door().LayoutError, match="fonts.missing_glyphs.policy"
    ):
        _compile(layout, fonts["handwritten"])


def test_a_key_the_registry_does_not_know_is_refused_by_name(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["corporate"], {"future.key": 1})

    with pytest.raises(door().LayoutError, match="future.key: key is not in"):
        _compile(layout, fonts["corporate"])


def test_a_consumed_key_the_translation_never_reads_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["corporate"], {"headings.h5": {"color": "ink"}})

    with pytest.raises(door().LayoutError, match="headings.h5.color"):
        _compile(layout, fonts["corporate"])


# Palette colours that only a later stage paints (tables, series, rules) are
# carried as variables; the stage that paints them refuses their absence.
LATER = (
    "palette.table_",
    "palette.series",
    "palette.accent",
    "palette.rule",
    "palette.ink_muted",
)
OPTIONAL = ("fonts.table.figures", "callouts.keep_whole")
DECLARED_KINDS = "callouts.colors."
"""A callout kind exists because the layout declares it; dropping one drops
the rules of that kind and is not an error."""


def _required(path: str) -> bool:
    return path not in OPTIONAL and not path.startswith(
        (*LATER, DECLARED_KINDS)
    )


@pytest.mark.parametrize("layout_id", ["corporate", "handwritten"])
def test_a_missing_key_is_refused_by_its_path(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts[layout_id]
    checked = 0
    for path in sorted(consumed_paths(layout)):
        if not _required(path):
            continue
        broken = edited(layout, drop=[path])
        with pytest.raises(door().LayoutError) as caught:
            _compile(broken, fonts[layout_id])
        assert path in str(caught.value), path
        checked += 1
    assert checked > 80


def test_a_font_figures_key_is_optional_and_changes_the_css(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    plain = edited(layouts["corporate"], drop=["fonts.table.figures"])

    with_figures = _compile(layouts["corporate"], fonts["corporate"])
    without = _compile(plain, fonts["corporate"])

    assert "--epy-numeric-table" in variables(with_figures.css)
    assert "--epy-numeric-table" not in variables(without.css)


# --- no dead keys: changing any consumed key changes the output -----------

SWAP = {
    "fonts.*.weight": {"regular": "bold", "bold": "regular"},
    "headings.*.weight": {"regular": "bold", "bold": "regular"},
    "headings.*.style": {"normal": "italic", "italic": "normal"},
    "headings.*.align": {"left": "center", "center": "left"},
    "type_scale.body.align": {"justify": "left", "left": "justify"},
    "type_scale.body.paragraph": {"space": "indent", "indent": "space"},
    "type_scale.*.case": {
        "none": "upper",
        "upper": "none",
        "small_caps": "none",
    },
    "headings.*.rule": {
        "none": "below",
        "below": "none",
        "above": "none",
        "double_below": "none",
    },
    "headings.*.color": {"ink": "ink_muted"},
    "headings.*.rule_color": {"accent": "rule", "rule": "accent"},
    "decorations.chapter_opener.title_color": {"none": "accent"},
    "tables.rules": {
        "booktabs": "grid",
        "horizontal": "grid",
        "grid": "horizontal",
    },
    "tables.head_style": {"fill": "rule", "rule": "fill"},
    "tables.head_weight": {"regular": "bold", "bold": "regular"},
    "tables.ruling.pens.*.color": {"ink": "ink_muted", "table_rule": "ink"},
    "callouts.style": {"box": "bar", "bar": "box", "label": "box"},
    "callouts.title_weight": {"regular": "bold", "bold": "regular"},
    "callouts.title_case": {"none": "upper", "upper": "none"},
    "headings.number_color": {
        "h1": "h2",
        "h2": "h1",
        "h3": "h1",
        "h4": "h1",
        "ink_muted": "ink",
        "ink": "ink_muted",
    },
}
REFUSED = (
    "fonts.*.asset_id",
    "fonts.*.policy",
    "code.block.use_type_scale",
)


def _pattern(path: str) -> str | None:
    from epy_export._core._styles._registry import matches

    for pattern in (*SWAP, *REFUSED):
        if matches(pattern, path):
            return pattern
    return None


def _mutate(path: str, value: Any) -> Any:
    if isinstance(value, bool):
        return not value
    if path.startswith("palette."):
        if path == "palette.series":
            return [[255 - c for c in value[0]], *value[1:]]
        return [255 - c for c in value]
    if path.startswith("callouts.colors."):
        return [255 - c for c in value]
    if value == "none" and path.startswith("tables.ruling.pens."):
        return {"color": "ink", "pt": 1.0, "second_pt": 0.0}
    if isinstance(value, (int, float)):
        return value + 1
    pattern = _pattern(path)
    assert pattern is not None, f"no swap for {path}"
    swap = SWAP[pattern]
    return swap.get(value, "ink_muted" if value != "ink_muted" else "ink")


def _get(layout: Mapping[str, Any], path: str) -> Any:
    node: Any = layout
    for part in path.split("."):
        node = node[part]
    return node


def _activation(path: str) -> dict[str, Any]:
    """Edits that make a conditionally effective key effective."""
    parts = path.split(".")
    if parts[0] == "headings" and parts[-1] in {"rule_pt", "rule_color"}:
        return {f"headings.{parts[1]}.rule": "below"}
    if parts[0] == "type_scale" and parts[-1].startswith("space_"):
        return {f"headings.{parts[1]}.run_in": False}
    if path == "headings.number_color":
        return {"headings.numbering": True}
    if path in {"callouts.bar_pt", "callouts.fill_alpha"}:
        return {"callouts.style": "bar"}
    if path == "callouts.box_border_em":
        return {"callouts.style": "box"}
    return {}


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_changing_a_consumed_key_changes_the_output(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = layouts[layout_id]
    dead = []
    for path in sorted(consumed_paths(layout)):
        if _pattern(path) in REFUSED:
            continue
        if path.startswith("tables.rule_pt.") and "ruling" in layout["tables"]:
            continue  # a declared ruling names every pen and replaces these
        base = edited(layout, _activation(path))
        if path == "fonts.table.figures":
            changed = edited(base, drop=[path])
        else:
            changed = edited(base, {path: _mutate(path, _get(base, path))})
        before = _compile(base, fonts[layout_id])
        after = _compile(changed, fonts[layout_id])
        if (before.css, before.faces) == (after.css, after.faces):
            dead.append(path)
    assert dead == []


@pytest.mark.parametrize(
    ("layout_id", "path", "value"),
    [
        ("corporate", "fonts.body.asset_id", "font_roboto"),
        ("handwritten", "fonts.missing_glyphs.asset_id", "font_roboto"),
        ("handwritten", "fonts.missing_glyphs.policy", "drop"),
        ("handwritten", "code.block.use_type_scale", False),
    ],
)
def test_changing_a_font_asset_or_policy_is_refused_not_ignored(
    layout_id: str,
    path: str,
    value: str | bool,
    layouts: Mapping[str, Mapping[str, Any]],
    fonts: Mapping[str, Any],
) -> None:
    layout = edited(layouts[layout_id], {path: value})

    with pytest.raises(door().LayoutError, match=path.replace(".", r"\.")):
        _compile(layout, fonts[layout_id])


def test_resolving_the_fonts_of_the_changed_asset_changes_the_faces(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["minimal"], {"fonts.body.asset_id": "font_roboto"})
    resolved = resolve_style_fonts(layout)

    sheet = _compile(layout, resolved)

    assert "Roboto" in {f.family for f in sheet.faces}
    assert sheet.css != _compile(layouts["minimal"], fonts["minimal"]).css


# --- block code and the chapter opener -----------------------------------

BLOCK_LAYOUTS = ("classic", "handwritten")


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_block_code_follows_the_layout_that_declares_it(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    block = layouts[layout_id].get("code", {}).get("block")

    got = declared(sheets[layout_id].css, "pre, pre code")

    if block is None:
        # No size, leading or slant is asked for, but block code is never
        # justified in any layout (a justified body must not stretch it).
        assert got == {"text-align": "left", "text-align-last": "left"}
        assert layout_id not in BLOCK_LAYOUTS
        return
    assert layout_id in BLOCK_LAYOUTS
    assert got == {
        "font-size": "var(--epy-size-code)",
        "line-height": "var(--epy-leading-code)",
        "font-style": "italic" if block["italic"] else "normal",
        "text-align": "left",
        "text-align-last": "left",
    }


def test_block_code_slant_follows_the_flag(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    upright = edited(layouts["handwritten"], {"code.block.italic": False})

    sheet = _compile(upright, fonts["handwritten"])
    got = declared(sheet.css, "pre, pre code")

    assert got["font-style"] == "normal"


def test_a_block_missing_its_slant_is_refused_by_its_path(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(layouts["classic"], {"code.block.italic": "yes"})

    with pytest.raises(door().LayoutError, match=r"code\.block\.italic"):
        _compile(layout, fonts["classic"])


@pytest.mark.parametrize("layout_id", LAYOUT_IDS)
def test_the_chapter_opener_title_takes_the_declared_colour(
    layout_id: str,
    layouts: Mapping[str, Mapping[str, Any]],
    sheets: Mapping[str, StyleSheet],
) -> None:
    colour = layouts[layout_id]["decorations"]["chapter_opener"]["title_color"]

    got = declared(sheets[layout_id].css, ".epy-chapter-opener h1")

    if colour == "none":
        assert got == {}
    else:
        assert got == {"color": f"var(--epy-{colour.replace('_', '-')})"}


def test_both_kinds_of_opener_colour_occur_in_the_nine_layouts(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    colours = {
        layout["decorations"]["chapter_opener"]["title_color"] == "none"
        for layout in layouts.values()
    }

    assert colours == {True, False}


def test_an_opener_colour_that_is_no_palette_role_is_refused(
    layouts: Mapping[str, Mapping[str, Any]], fonts: Mapping[str, Any]
) -> None:
    layout = edited(
        layouts["corporate"],
        {"decorations.chapter_opener.title_color": "no_such_role"},
    )

    with pytest.raises(door().LayoutError, match="palette.no_such_role"):
        _compile(layout, fonts["corporate"])


def test_a_layout_without_a_companion_publishes_no_companion_family(
    layouts: Mapping[str, Mapping[str, Any]],
) -> None:
    from epy_export._core._styles._fonts import resolve_style_fonts

    layout = edited(layouts["corporate"], drop=["fonts.missing_glyphs"])

    sheet = _compile(layout, resolve_style_fonts(layout))

    assert "--epy-font-companion" not in variables(sheet.css)
    assert declared(sheet.css, ".epy-companion") == {}
