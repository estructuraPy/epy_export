"""The insert palette: declared templates, label finding, es/en kind names."""

from __future__ import annotations

import json

import pytest

from epy_export._core._loaders import SETTINGS
from epy_export._core._markdown_writers import _snippets as snippets
from epy_export._core._markdown_writers._snippets import Label, SnippetError


def test_labels_of_each_kind_come_in_document_order() -> None:
    text = (
        "![a](a.png){#fig-one width=80%}\n"
        ": cap {#tbl-two}\n"
        "$$ x $$ {#eq-three}\n"
        "## T {#sec-four}\n"
    )

    assert snippets.find_labels(text) == [
        Label("fig", "fig-one"),
        Label("tbl", "tbl-two"),
        Label("eq", "eq-three"),
        Label("sec", "sec-four"),
    ]


def test_a_repeated_label_is_listed_once() -> None:
    labels = snippets.find_labels("{#fig-a} {#fig-a} {#fig-b}")
    names = [label.name for label in labels]

    assert names == ["fig-a", "fig-b"]


def test_a_text_without_labels_has_none() -> None:
    assert snippets.find_labels("") == []


def test_every_label_kind_is_named_in_both_languages() -> None:
    assert snippets.label_kinds() == ("fig", "tbl", "eq", "sec")
    for kind in snippets.label_kinds():
        es = snippets.kind_description(kind, "es")
        en = snippets.kind_description(kind, "en")
        assert es and en and es != en


def test_a_kind_is_named_in_the_language_asked() -> None:
    assert snippets.kind_description("fig", "en") == "Figure"
    assert snippets.kind_description("eq", "es") == "Ecuación"


def test_an_undeclared_kind_is_refused_by_name() -> None:
    with pytest.raises(SnippetError, match="'xyz'.*fig"):
        snippets.kind_description("xyz", "en")


def test_an_undeclared_language_is_refused_by_name() -> None:
    with pytest.raises(SnippetError, match="'fr'"):
        snippets.kind_description("fig", "fr")


def test_the_block_templates_carry_the_token_the_editor_selects() -> None:
    assert "{#fig-LABEL" in snippets.template("figure")
    assert "{#tbl-LABEL}" in snippets.template("table")
    assert "{#eq-LABEL}" in snippets.template("equation")
    assert "CODE" in snippets.template("code")
    assert snippets.template("link") == "[TEXT](URL)"
    assert "{#sec-LABEL}" in snippets.template("section_heading")


def test_an_undeclared_template_is_refused_by_name() -> None:
    with pytest.raises(SnippetError, match="'hologram'.*figure"):
        snippets.template("hologram")


def test_the_callouts_are_the_five_quarto_kinds() -> None:
    assert snippets.callout_kinds() == (
        "note",
        "tip",
        "warning",
        "important",
        "caution",
    )
    assert "callout-note" in snippets.callout_template("note")
    assert 'title="TITLE"' in snippets.callout_template("tip")
    assert "TITLE" not in snippets.callout_template("note")


def test_an_undeclared_callout_is_refused_not_turned_into_a_note() -> None:
    with pytest.raises(SnippetError, match="'banner'"):
        snippets.callout_template("banner")


def test_the_token_to_select_follows_each_template() -> None:
    assert snippets.primary_placeholder("figure") == "LABEL"
    assert snippets.primary_placeholder("code") == "CODE"
    assert snippets.primary_placeholder("callout") == "TITLE"
    with pytest.raises(SnippetError, match="'hologram'"):
        snippets.primary_placeholder("hologram")


def test_every_template_names_its_token_inside_it() -> None:
    for name in ("figure", "table", "equation", "code", "link"):
        assert snippets.primary_placeholder(name) in snippets.template(name)


def test_an_inserted_image_carries_its_label_and_width() -> None:
    md = snippets.image_markdown("Cap", "figures/a.png", "cap", "60%")

    assert md == "![Cap](figures/a.png){#fig-cap width=60%}"
    assert snippets.find_labels(md) == [Label("fig", "fig-cap")]


def test_the_declared_file_is_plain_json_with_its_audit_fields() -> None:
    data = json.loads(
        (SETTINGS / "snippets.epyson").read_text(encoding="utf-8")
    )

    assert data["setting_id"] == "snippets"
    assert data["audit_status"] == "n_a"
