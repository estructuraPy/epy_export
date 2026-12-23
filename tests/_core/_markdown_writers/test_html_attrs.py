"""Pandoc attribute blocks."""

from __future__ import annotations

from epy_export._core._markdown_writers._html_attrs import (
    Attrs,
    parse_attrs,
    split_trailing_attrs,
)


def test_ids_classes_and_pairs_are_read_in_order() -> None:
    attrs = parse_attrs('#sec-a .one .two width=50% title="Two words"')
    assert attrs == Attrs(
        "sec-a", ("one", "two"), (("width", "50%"), ("title", "Two words"))
    )


def test_typographic_quotes_are_accepted() -> None:
    attrs = parse_attrs("title=\u201cCurly value\u201d alt='single'")
    assert attrs is not None
    assert attrs.pairs == (("title", "Curly value"), ("alt", "single"))


def test_a_raw_format_marker() -> None:
    attrs = parse_attrs("=html")
    assert attrs is not None
    assert attrs.raw_format == "html"


def test_prose_in_braces_is_not_attributes() -> None:
    assert parse_attrs("just some words") is None
    assert parse_attrs("") == Attrs()


def test_token_attrs_form() -> None:
    attrs = Attrs("i", ("a", "b"), (("k", "v"),))
    assert attrs.as_token_attrs() == {"id": "i", "class": "a b", "k": "v"}
    assert Attrs().as_token_attrs() == {}


def test_trailing_attrs_are_split_off() -> None:
    assert split_trailing_attrs("Title {#id .unnumbered}") == (
        "Title",
        Attrs("id", ("unnumbered",)),
    )
    assert split_trailing_attrs("No attrs here") == ("No attrs here", None)
    assert split_trailing_attrs("Set {not attrs at all}") == (
        "Set {not attrs at all}",
        None,
    )
