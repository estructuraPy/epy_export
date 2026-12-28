"""Stored theme blocks: the one shape loads, every other shape is refused."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from epy_export._ui import _theme, _theme_style
from epy_export._ui._theme_style import ThemeError


def _scales() -> dict[str, dict[str, object]]:
    return {
        role: {"size": 12.0 + i, "weight": "700" if i < 6 else "400"}
        for i, role in enumerate(_theme_style.SCALE_ROLES)
    }


def suite_theme() -> dict[str, object]:
    """A theme in the suite's one shape (fixture, not real data)."""
    return {
        "id": "suite-sample",
        "display_name": "Suite sample",
        "palette": dict(_theme.PALETTES["craft"]),
        "document_layout": "corporate",
        "typography": {
            "fonts": {
                "text": "Calibri",
                "text_fallback": "Arial, sans-serif",
                "code": "Consolas",
                "code_fallback": "monospace",
            },
            "scales": _scales(),
            "heading_color": "#33415c",
            "mark_color": "#b08d57",
        },
        "callouts": {
            kind: {"bg": "#eaf2fb", "border": "#2f6fbf"}
            for kind in _theme_style.CALLOUT_KINDS
        },
    }


def papers_theme() -> dict[str, object]:
    """A theme in the old ``epy_papers`` shape, which is refused."""
    return {
        "display_name": "Papers sample",
        "palette": {
            "page": {
                "background": [255, 255, 255],
                "text": [26, 26, 26],
                "header_color": [51, 65, 92],
            },
            "code": {"background": [245, 245, 245], "text": [26, 26, 26]},
            "colors": {"primary": [51, 65, 92]},
        },
    }


@pytest.fixture(autouse=True)
def themes_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    directory = tmp_path / "themes"
    monkeypatch.setenv("EPY_SUITE_THEMES_DIR", str(directory))
    _theme.use_namespace("")
    _theme.reload_user_themes()
    return directory


def test_a_suite_theme_file_loads_unchanged(themes_dir: Path) -> None:
    themes_dir.mkdir()
    path = themes_dir / "suite-sample.epyson"
    path.write_text(json.dumps(suite_theme()), encoding="utf-8")
    before = path.read_text(encoding="utf-8")

    _theme.reload_user_themes()
    theme = _theme.read_user_theme("suite-sample")

    assert path.read_text(encoding="utf-8") == before
    assert theme.name == "Suite sample"
    assert theme.palette == _theme.PALETTES["craft"]
    assert theme.typography is not None and theme.callouts is not None
    assert theme.typography["fonts"]["text"] == "Calibri"
    assert theme.typography["fonts"]["code_fallback"] == "monospace"
    assert theme.typography["scales"]["h1"] == {"size": 12.0, "weight": 700}
    assert theme.typography["heading_color"] == "#33415c"
    assert theme.typography["mark_color"] == "#b08d57"
    assert theme.callouts["note"] == {"bg": "#eaf2fb", "border": "#2f6fbf"}
    assert _theme.theme_palette("suite-sample") == theme.palette


def test_a_papers_theme_file_is_refused_by_file_and_key(
    themes_dir: Path,
) -> None:
    themes_dir.mkdir()
    path = themes_dir / "papers-sample.epyson"
    path.write_text(json.dumps(papers_theme()), encoding="utf-8")

    with pytest.raises(ThemeError, match=r"papers-sample\.epyson.*'page'"):
        _theme.read_theme_file(path)
    _theme.reload_user_themes()
    assert "papers-sample" not in _theme.names()
    assert not hasattr(_theme_style, "from_papers")


def test_a_top_level_key_outside_the_shape_is_refused(
    themes_dir: Path,
) -> None:
    themes_dir.mkdir()
    for key in ("font_families", "treatment", "layout_name"):
        path = themes_dir / "old.epyson"
        stored = json.dumps(suite_theme() | {key: "x"})
        path.write_text(stored, encoding="utf-8")
        with pytest.raises(ThemeError, match=rf"old\.epyson.*{key!r}"):
            _theme.read_theme_file(path)


def test_the_papers_callouts_form_is_refused() -> None:
    callouts = {"types": suite_theme()["callouts"]}
    with pytest.raises(ThemeError, match="missing note"):
        _theme_style.parse_callouts(callouts, "t")


def test_a_json_file_wins_over_an_epyson_of_the_same_id(
    themes_dir: Path,
) -> None:
    themes_dir.mkdir()
    (themes_dir / "x.epyson").write_text(
        json.dumps(suite_theme() | {"display_name": "Epyson"}),
        encoding="utf-8",
    )
    (themes_dir / "x.json").write_text(
        json.dumps(
            {
                "display_name": "Json",
                "palette": dict(_theme.PALETTES["craft"]),
            }
        ),
        encoding="utf-8",
    )
    (themes_dir / "bad.json").write_text("{", encoding="utf-8")

    _theme.reload_user_themes()

    assert _theme.display_name("x") == "Json"
    assert "bad" not in _theme.names()
    _theme.delete_user_theme("x")
    assert list(themes_dir.glob("x.*")) == []


def test_the_superset_round_trips_and_leaves_leaves_on_one_line(
    themes_dir: Path,
) -> None:
    typography = {
        "fonts": {"text": "Calibri", "code": "Consolas"},
        "scales": _scales(),
        "heading_color": "#112233",
        "mark_color": "#ffee00",
    }
    callouts = {
        kind: {"bg": "#eeeeee", "border": "#222222"}
        for kind in _theme_style.CALLOUT_KINDS
    }
    theme_id = _theme.save_user_theme(
        "Full",
        _theme.PALETTES["craft"],
        typography=typography,
        callouts=callouts,
    )

    stored = _theme.read_user_theme(theme_id)
    text = (themes_dir / "full.json").read_text(encoding="utf-8")

    assert stored.typography is not None
    assert stored.typography["scales"]["h2"] == {"size": 13.0, "weight": 700}
    assert stored.callouts == callouts
    assert '"h1": {"size": 12.0, "weight": 700}' in text
    assert '"fonts": {"text": "Calibri", "code": "Consolas"}' in text
    assert json.loads(text)["id"] == "full"


def test_theme_css_overrides_only_what_the_theme_carries() -> None:
    plain = _theme.save_user_theme("Plain", _theme.PALETTES["craft"])
    assert _theme.theme_css(plain) == _theme.theme_css("corporate")
    typography = _theme_style.identity_values(_theme.theme_css("corporate"))[0]
    callouts = _theme_style.identity_values(_theme.theme_css("corporate"))[1]
    typography["fonts"]["text"] = "Zeta"
    full = _theme.save_user_theme(
        "Doc",
        _theme.PALETTES["craft"],
        typography=typography,
        callouts=callouts,
    )

    css = _theme.theme_css(full)

    assert css.startswith(_theme.theme_css("corporate"))
    tail = css.removeprefix(_theme.theme_css("corporate"))
    assert '"Zeta", var(--epy-font-body)' in tail
    assert "h6 {" in tail
    assert ".callout-caution .callout-title" in tail
    assert "mark {" in tail
    assert _theme.theme_css(full, "report") != css


def test_theme_css_refuses_a_chrome_only_palette_and_an_unknown_id() -> None:
    with pytest.raises(ThemeError, match="chrome only"):
        _theme.theme_css("craft")
    with pytest.raises(ThemeError, match="'nope' is not a theme"):
        _theme.theme_css("nope")


def test_the_readers_refuse_by_name() -> None:
    with pytest.raises(ThemeError, match="built-in theme, not a stored"):
        _theme.read_user_theme("craft")
    with pytest.raises(ThemeError, match="'nope'"):
        _theme.read_user_theme("nope")
    with pytest.raises(ThemeError, match="'nope'"):
        _theme.theme_palette("nope")
    assert _theme.theme_palette("craft") == _theme.PALETTES["craft"]
    with pytest.raises(ThemeError, match="'nope'"):
        _theme.delete_user_theme("nope")
    with pytest.raises(ThemeError, match="built-in theme and cannot"):
        _theme.delete_user_theme("craft")


def test_read_theme_file_refuses_each_malformed_file(tmp_path: Path) -> None:
    def refuse(body: str, match: str) -> None:
        path = tmp_path / "t.json"
        path.write_text(body, encoding="utf-8")
        with pytest.raises(ThemeError, match=match):
            _theme.read_theme_file(path)

    refuse("{", "cannot be read")
    refuse("[]", "JSON object")
    refuse("{}", "needs a palette")
    refuse('{"palette": {"primary": "red"}}', "invalid colour")
    refuse(
        json.dumps({"palette": _theme.PALETTES["craft"], "typography": 3}),
        "expected an object",
    )
    refuse(
        json.dumps({"palette": _theme.PALETTES["craft"], "callouts": {}}),
        "missing note",
    )


def test_block_validation_names_the_key() -> None:
    good = {"fonts": {"text": "A", "code": "B"}, "scales": _scales()}
    with pytest.raises(ThemeError, match="fonts: missing code"):
        _theme_style.parse_typography(
            {"fonts": {"text": "A"}, "scales": _scales()}, "t"
        )
    with pytest.raises(ThemeError, match="fonts.text: empty"):
        _theme_style.parse_typography(
            good | {"fonts": {"text": " ", "code": "B"}}, "t"
        )
    with pytest.raises(ThemeError, match="scales: missing"):
        _theme_style.parse_typography(good | {"scales": {}}, "t")
    bad_size = {**_scales(), "h1": {"size": 500, "weight": 700}}
    with pytest.raises(ThemeError, match="h1.size"):
        _theme_style.parse_typography(good | {"scales": bad_size}, "t")
    bad_size["h1"] = {"size": "x", "weight": 700}
    with pytest.raises(ThemeError, match="h1.size"):
        _theme_style.parse_typography(good | {"scales": bad_size}, "t")
    bad_weight = {**_scales(), "h1": {"size": 12, "weight": 650}}
    with pytest.raises(ThemeError, match="h1.weight"):
        _theme_style.parse_typography(good | {"scales": bad_weight}, "t")
    bad_weight["h1"] = {"size": 12, "weight": "bold"}
    with pytest.raises(ThemeError, match="h1.weight"):
        _theme_style.parse_typography(good | {"scales": bad_weight}, "t")
    bad_weight["h1"] = {"size": 12}
    with pytest.raises(ThemeError, match="h1: missing weight"):
        _theme_style.parse_typography(good | {"scales": bad_weight}, "t")
    with pytest.raises(ThemeError, match="not a colour"):
        _theme_style.parse_typography(good | {"mark_color": "zz"}, "t")
    with pytest.raises(ThemeError, match="not a colour"):
        _theme_style.hex_color([1, 2], "x")
    assert _theme_style.hex_color("ABCDEF", "x") == "#abcdef"


def test_the_editor_defaults_come_from_every_identity() -> None:
    for identity in _theme.list_layout_ids():
        typography, callouts = _theme_style.identity_values(
            _theme.theme_css(identity)
        )
        assert set(typography["scales"]) == set(_theme_style.SCALE_ROLES)
        assert set(callouts) == set(_theme_style.CALLOUT_KINDS)
    with pytest.raises(ThemeError, match="declares no --epy-weight-heading"):
        _theme_style.identity_values("")
    css = ":root {" + "".join(
        f"--epy-{k}: {v};"
        for k, v in {
            "weight-heading": "700", "size-h1": "1pt", "size-h2": "1pt",
            "size-h3": "1pt", "size-h4": "1pt", "size-body": "1pt",
            "size-caption": "1pt", "weight-body": "400",
            "font-body": "A", "font-code": "B", "h1": "#000000",
            "accent": "#000000", "page": "#ffffff",
        }.items()
    ) + "}"
    with pytest.raises(ThemeError, match="no .callout-note"):
        _theme_style.identity_values(css)


def test_contrast_and_a_typography_without_colours() -> None:
    assert _theme_style.contrast("#fff") == "#000000"
    assert _theme_style.contrast("#000000") == "#ffffff"
    typography = {"fonts": {"text": "A", "code": "B"}, "scales": _scales()}
    theme_id = _theme.save_user_theme(
        "Bare", _theme.PALETTES["craft"], typography=typography
    )
    css = _theme_style.override_css(_theme.read_user_theme(theme_id))
    assert "mark {" not in css
    assert "h1 { font-family" in css
    assert ".callout-note" not in css
    with pytest.raises(ThemeError, match="invalid colour"):
        _theme.save_user_theme("Bad", {"primary": "x"})
