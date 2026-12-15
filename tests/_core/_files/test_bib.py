"""BibTeX reader and writer: parsing, labels, keys, serialisation, append."""

from __future__ import annotations

from pathlib import Path

from epy_export._core._files import _bib as bib

SAMPLE = """@article{smith2020,
  author = {Smith, John and Doe, Jane},
  title = {A study},
  year = {2020}
}

@misc{bare,
}
"""


def test_parse_bib_text_reads_key_type_and_metadata() -> None:
    first, second = bib.parse_bib_text(SAMPLE)

    assert (first.key, first.type) == ("smith2020", "article")
    assert first.author == "Smith, John and Doe, Jane"
    assert (first.title, first.year) == ("A study", "2020")
    assert (second.key, second.title, second.author, second.year) == (
        "bare",
        "",
        "",
        "",
    )
    assert bib.parse_bib_text("no entries here") == []


def test_parse_bib_file_reads_a_file_and_answers_empty_when_unreadable(
    tmp_path: Path,
) -> None:
    path = tmp_path / "refs.bib"
    path.write_text(SAMPLE, encoding="utf-8")

    assert [e.key for e in bib.parse_bib_file(path)] == ["smith2020", "bare"]
    assert bib.parse_bib_file(tmp_path / "missing.bib") == []
    assert bib.keys_in_file(path) == {"smith2020", "bare"}


def test_short_label_shortens_names_and_long_titles() -> None:
    comma = bib.BibEntry("k", "article", "T", "Smith, John", "2020")
    assert comma.short_label() == "@k  — Smith · 2020 · T"
    spaced = bib.BibEntry("k", "book", author="John Ronald Tolkien")
    assert spaced.short_label() == "@k  — Tolkien"
    long = bib.BibEntry("k", "misc", title="x" * 80)
    assert long.short_label() == "@k  — " + "x" * 57 + "..."
    assert bib.BibEntry("k", "misc").short_label() == "@k"
    blank_author = bib.BibEntry("k", "misc", author=" ")
    assert blank_author.short_label() == "@k  — "


def test_the_draft_yields_filled_fields_in_canonical_order() -> None:
    draft = bib.BibEntryDraft(
        key="k", year="2020", author=" A ", title="T", note=" "
    )

    assert list(draft.iter_filled_fields()) == [
        ("author", "A"),
        ("title", "T"),
        ("year", "2020"),
    ]


def test_missing_required_names_the_empty_fields_and_the_key() -> None:
    draft = bib.BibEntryDraft(type="article", author="A")
    assert draft.missing_required() == ["key", "title", "journal", "year"]
    unknown = bib.BibEntryDraft(type="other", key="k")
    assert unknown.missing_required() == []
    assert set(bib.REQUIRED_FIELDS) == set(bib.ENTRY_TYPES)


def test_suggest_key_folds_the_family_name_and_appends_the_year() -> None:
    assert bib.suggest_key("Muñoz, Ana and Lee, B", " 2021 ") == "munoz2021"
    assert bib.suggest_key("Ana Pérez", "2020") == "perez2020"
    assert bib.suggest_key("", "2020") == "2020"
    assert bib.suggest_key("Lee", "") == "lee"
    assert bib.suggest_key(" ", " ") == ""


def test_serialize_draft_aligns_the_equals_signs() -> None:
    draft = bib.BibEntryDraft(
        type="book", key=" k ", author="A", title="T", publisher="P"
    )

    assert bib.serialize_draft(draft) == (
        "@book{k,\n"
        "  author    = {A},\n"
        "  title     = {T},\n"
        "  publisher = {P}\n"
        "}\n"
    )


def test_append_creates_then_separates_entries(tmp_path: Path) -> None:
    path = tmp_path / "refs.bib"
    one = bib.BibEntryDraft(type="misc", key="one", title="One")
    two = bib.BibEntryDraft(type="misc", key="two", title="Two")

    bib.append_entry_to_file(path, one)
    first = path.read_text(encoding="utf-8")
    assert first == bib.serialize_draft(one)
    bib.append_entry_to_file(path, two)
    assert path.read_text(encoding="utf-8") == (
        first + "\n" + bib.serialize_draft(two)
    )

    path.write_text("@misc{x,}", encoding="utf-8")
    bib.append_entry_to_file(path, one)
    assert path.read_text(encoding="utf-8").startswith("@misc{x,}\n\n@misc")

    path.write_text("@misc{x,}\n\n", encoding="utf-8")
    bib.append_entry_to_file(path, one)
    assert path.read_text(encoding="utf-8") == (
        "@misc{x,}\n\n" + bib.serialize_draft(one)
    )
    assert bib.keys_in_file(path) == {"x", "one"}
