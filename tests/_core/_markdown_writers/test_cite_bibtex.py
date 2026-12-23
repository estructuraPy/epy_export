"""The BibTeX reader: entries, macros, names and TeX accents."""

from __future__ import annotations

import pytest

from epy_export._core._markdown_writers._cite_bibtex import (
    BibName,
    BibtexError,
    clean,
    parse_bibtex,
)

SAMPLE = r"""
% a comment line
@comment{ignored}
@preamble{"\newcommand{\x}{y}"}
@string{jos = "Journal of Stuff"}
@article{smith2020,
  author = {Smith, John A. and van der Berg, Jan and {Acme Ingeniería}},
  title = {A {Study} of "things"},
  journal = jos # " Letters",
  year = 2020,
  month = jan,
  pages = {45--67},
  note = "quoted {with braces} value",
}
@Book(lee2018,
  author = "Ann Lee and Bo Kim",
  title = {The Big Book},
  year = {2018}
)
@article{smith2020, title = {duplicate key is ignored}}
not an entry @ here
"""


def test_entries_are_read_in_file_order_with_their_fields() -> None:
    entries = parse_bibtex(SAMPLE)
    assert list(entries) == ["smith2020", "lee2018"]
    smith = entries["smith2020"]
    assert smith.kind == "article"
    assert smith.fields["journal"] == "Journal of Stuff Letters"
    assert smith.fields["month"] == "January"
    assert smith.fields["year"] == "2020"
    assert smith.fields["note"] == "quoted {with braces} value"
    assert smith.fields["title"] == 'A {Study} of "things"'


def test_the_first_entry_of_a_repeated_key_wins() -> None:
    assert "duplicate" not in parse_bibtex(SAMPLE)["smith2020"].fields["title"]


def test_parenthesised_entries_and_quoted_values_are_read() -> None:
    lee = parse_bibtex(SAMPLE)["lee2018"]
    assert lee.kind == "book"
    assert lee.fields["author"] == "Ann Lee and Bo Kim"


def test_authors_are_split_into_names() -> None:
    smith = parse_bibtex(SAMPLE)["smith2020"]
    assert smith.authors == (
        BibName("Smith", "John A."),
        BibName("van der Berg", "Jan"),
        BibName("Acme Ingeniería", literal=True),
    )
    lee = parse_bibtex(SAMPLE)["lee2018"]
    assert lee.authors == (BibName("Lee", "Ann"), BibName("Kim", "Bo"))
    assert lee.editors == ()


def test_single_word_and_particle_names() -> None:
    entry = parse_bibtex(
        "@misc{k, author = {Plato and Ludwig van Beethoven and "
        "Doe, Jr., John}}"
    )["k"]
    assert entry.authors[0] == BibName("Plato")
    assert entry.authors[1] == BibName("van Beethoven", "Ludwig")
    assert entry.authors[2] == BibName("Doe", "Jr., John")
    three = parse_bibtex("@misc{k, author = {John A. Smith}}")["k"]
    assert three.authors == (BibName("Smith", "John A."),)


def test_an_entry_without_a_key_is_refused() -> None:
    with pytest.raises(BibtexError, match="no citation key"):
        parse_bibtex("@article{ title = {x} }")


@pytest.mark.parametrize(
    "text",
    [
        "@article{k, title = {unclosed",
        '@article{k, title = "unclosed}',
        "@article{k, title = }",
        "@article{k, title = %}",
        "@article(k, title = {x}",
    ],
)
def test_a_malformed_source_is_named(text: str) -> None:
    with pytest.raises(BibtexError):
        parse_bibtex(text)


def test_an_unknown_macro_is_kept_as_written() -> None:
    entry = parse_bibtex("@misc{k, title = unknownmacro}")["k"]
    assert entry.fields["title"] == "unknownmacro"


def test_string_without_assignment_is_skipped() -> None:
    assert parse_bibtex("@string{oops}\n@misc{k, title = {t}}")["k"]


def test_clean_decodes_accents_and_removes_braces() -> None:
    assert clean(r"Garc{\'i}a") == "García"
    assert clean(r"\"Uber") == "Über"
    assert clean(r"Fa\c{c}ade") == "Façade"
    assert clean(r"{\v S}koda") == "Škoda"
    assert clean(r"Stra{\ss}e \& Co") == "Straße & Co"
    assert clean(r"\o{} and \AA ngstr") != ""
    assert clean("pp. 1--2 --- fin") == "pp. 1–2 — fin"
    assert clean("{Protected}  words~here") == "Protected words here"
