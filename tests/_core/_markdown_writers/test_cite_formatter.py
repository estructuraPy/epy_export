"""Citations and bibliography entries written from declared styles."""

from __future__ import annotations

import pytest

from epy_export._core._markdown_writers._cite_bibtex import parse_bibtex
from epy_export._core._markdown_writers._cite_formatter import (
    Bibliography,
    CitationItem,
    Run,
    runs_text,
)
from epy_export._core._markdown_writers._cite_style import load_styles

BIB = parse_bibtex(
    r"""
@article{smith2020, author = {Smith, John A. and Doe, Jane},
  title = {A study of things}, journal = {Journal of Stuff}, year = {2020},
  volume = {12}, number = {3}, pages = {45--67}, doi = {10.1/x}}
@article{smith2020b, author = {Smith, John A. and Doe, Jane},
  title = {Another study}, journal = {Journal of Stuff}, year = {2020}}
@book{lee2018, author = {Lee, Ann and Kim, Bo and Park, Cy and Ng, Di},
  title = {The Big Book of {NASA} Facts: A Tale}, publisher = {Pub House},
  address = {Boston}, year = {2018}, edition = {2}}
@book{three, author = {Aa, A. and Bb, B. and Cc, C.}, title = {Three},
  publisher = {P}, year = {2001}, edition = {11}}
@inproceedings{conf, author = {Solo, Han}, title = {On carbonite},
  booktitle = {Proc. of Things}, publisher = {IEEE}, year = {2015},
  pages = {1--2}}
@misc{web, title = {A page}, url = {https://example.org/x},
  howpublished = {The Web}, date = {2022-05-01}, organization = {Org}}
@techreport{nameless, title = {Report}, institution = {Inst}, year = {1999}}
@book{edited, editor = {Ed, Ita}, title = {Edited}, year = {2000},
  publisher = {Q}, address = {Rome}, edition = {Second}}
"""
)


def _bib(
    style: str, lang: str = "en", cited: tuple[str, ...] = ()
) -> Bibliography:
    bibliography = Bibliography(BIB, style, lang)
    bibliography.register(cited or ("smith2020", "lee2018"))
    return bibliography


def test_ieee_matches_the_reference_output() -> None:
    bib = _bib("ieee")
    cite = bib.cite(
        [CitationItem("smith2020", suffix="p. 3"), CitationItem("lee2018")]
    )
    assert runs_text(cite) == "[1, p. 3], [2]"
    rows = bib.rows()
    assert rows[0].label == "[1]"
    assert runs_text(rows[0].runs) == (
        "J. A. Smith and J. Doe, “A study of things,” Journal of Stuff, "
        "vol. 12, no. 3, pp. 45–67, 2020, doi: 10.1/x."
    )
    assert runs_text(rows[1].runs) == (
        "A. Lee, B. Kim, C. Park, and D. Ng, The big book of NASA facts: "
        "A tale, 2nd ed. Boston: Pub House, 2018."
    )
    assert any(r.italic and r.text == "Journal of Stuff" for r in rows[0].runs)
    assert any(r.href == "https://doi.org/10.1/x" for r in rows[0].runs)


def test_numeric_collapse_into_ranges_and_superscripts() -> None:
    bib = _bib("nature", cited=("smith2020", "lee2018", "three", "conf"))
    items = [CitationItem(k) for k in ("smith2020", "lee2018", "three")]
    (run,) = bib.cite(items)
    assert run.text == "1\u20133"
    assert run.sup is True
    pair = bib.cite([CitationItem("smith2020"), CitationItem("conf")])
    assert runs_text(pair) == "1,4"
    suffixed = bib.cite([CitationItem("smith2020", "see", "p. 3")])
    assert runs_text(suffixed) == "see 1, p. 3"
    assert [r.label for r in bib.rows()][:2] == ["1.", "2."]


def test_science_italic_numbers_and_missing_keys() -> None:
    bib = _bib("science")
    (run,) = bib.cite([CitationItem("smith2020"), CitationItem("nokey")])
    assert run.italic is True
    assert run.text == "(1, nokey?)"


def test_author_date_citations() -> None:
    bib = _bib("apa", cited=("smith2020", "lee2018", "conf"))
    assert runs_text(bib.cite([CitationItem("smith2020")])) == (
        "(Smith & Doe, 2020)"
    )
    assert runs_text(bib.cite([CitationItem("lee2018")])) == (
        "(Lee et al., 2018)"
    )
    assert (
        runs_text(bib.cite([CitationItem("smith2020", "see", "p. 3")]))
        == "(see Smith & Doe, 2020, p. 3)"
    )
    assert (
        runs_text(bib.cite([CitationItem("smith2020", suppress_author=True)]))
        == "(2020)"
    )
    assert (
        runs_text(bib.cite([CitationItem("smith2020"), CitationItem("conf")]))
        == "(Smith & Doe, 2020; Solo, 2015)"
    )
    assert runs_text(bib.cite([CitationItem("zzz")])) == "(zzz?)"


def test_in_text_citations() -> None:
    apa = _bib("apa")
    assert (
        runs_text(
            apa.cite([CitationItem("smith2020", suffix="p. 3")], in_text=True)
        )
        == "Smith & Doe (2020, p. 3)"
    )
    assert (
        runs_text(
            apa.cite(
                [CitationItem("smith2020", suppress_author=True)], in_text=True
            )
        )
        == "(2020)"
    )
    mla = _bib("modern-language-association")
    assert (
        runs_text(
            mla.cite([CitationItem("smith2020", suffix="45")], in_text=True)
        )
        == "Smith and Doe (45)"
    )
    assert runs_text(mla.cite([CitationItem("smith2020")], in_text=True)) == (
        "Smith and Doe"
    )
    assert (
        runs_text(mla.cite([CitationItem("smith2020", suffix="45")]))
        == "(Smith and Doe 45)"
    )


def test_two_works_of_the_same_author_and_year_get_letters() -> None:
    bib = _bib("apa", cited=("smith2020", "smith2020b"))
    assert runs_text(bib.cite([CitationItem("smith2020")])) == (
        "(Smith & Doe, 2020a)"
    )
    assert runs_text(bib.cite([CitationItem("smith2020b")])) == (
        "(Smith & Doe, 2020b)"
    )
    entries = [runs_text(r.runs) for r in bib.rows()]
    assert entries[0].startswith("Smith, J. A., & Doe, J. (2020a).")


def test_author_date_bibliography_is_sorted_and_hangs() -> None:
    bib = _bib("apa", cited=("smith2020", "lee2018"))
    rows = bib.rows()
    assert [r.key for r in rows] == ["lee2018", "smith2020"]
    assert rows[0].label == ""
    assert bib.hanging is True
    assert bib.kind == "author-date"


@pytest.mark.parametrize("style", load_styles().names)
def test_every_style_writes_every_entry_shape(style: str) -> None:
    bib = _bib(
        style,
        cited=(
            "smith2020",
            "lee2018",
            "three",
            "conf",
            "web",
            "nameless",
            "edited",
        ),
    )
    for row in bib.rows():
        text = runs_text(row.runs)
        assert text
        assert ".." not in text.replace("...", "")
    bib.cite(
        [
            CitationItem("smith2020"),
            CitationItem("lee2018"),
            CitationItem("three"),
        ]
    )


def test_spanish_terms_are_used() -> None:
    bib = _bib("ieee", "es", cited=("smith2020", "lee2018", "web"))
    rows = {r.key: runs_text(r.runs) for r in bib.rows()}
    assert "n.º 3" in rows["smith2020"]
    assert "2.ª ed." in rows["lee2018"]
    assert "[En línea]" in rows["web"]
    assert "Disponible en:" in rows["web"]


def test_names_without_authors_and_titles_in_sentence_case() -> None:
    bib = _bib("apa", cited=("nameless", "edited", "web"))
    text = {r.key: runs_text(r.runs) for r in bib.rows()}
    assert text["nameless"] == "(1999). Report. Inst."
    assert text["edited"].startswith("Ed, I.")
    assert "2000" in text["edited"]
    assert runs_text(bib.cite([CitationItem("nameless")])) == (
        "(Report, 1999)"
    )


def test_registration_ignores_unknown_keys_and_repeats() -> None:
    bib = Bibliography(BIB, "ieee", "en")
    bib.register(["zzz", "smith2020", "smith2020"])
    assert bib.number("smith2020") == 1
    assert len(bib.rows()) == 1


def test_runs_text_joins_runs() -> None:
    assert runs_text([Run("a"), Run("b", italic=True)]) == "ab"


EXTRA = parse_bibtex(
    r"""
@article{org, author = {{Acme Ingeniería} and Solo}, title = {Org work.},
  journal = {J}, year = {2001}, doi = {https://doi.org/10.9/z.}}
@misc{odd, author = {1 and 2 and Q, 1}, title = {Odd}, year = {2002}}
@misc{nodate, title = {Undated}, howpublished = {Somewhere}}
"""
)


def test_literal_names_dois_with_a_final_dot_and_odd_initials() -> None:
    bib = Bibliography(EXTRA, "ieee", "en")
    bib.register(["org", "odd", "nodate"])
    rows = {r.key: runs_text(r.runs) for r in bib.rows()}
    assert rows["org"].startswith("Acme Ingeniería and Solo")
    assert rows["org"].endswith("doi: 10.9/z.")
    assert ".." not in rows["org"]
    assert rows["odd"].startswith("1")
    assert "Undated" in rows["nodate"]
    apa = Bibliography(EXTRA, "apa", "en")
    apa.register(["org", "nodate"])
    assert runs_text(apa.cite([CitationItem("nodate")])) == "(Undated)"


def test_spanish_and_in_author_date_citations() -> None:
    bib = _bib("chicago-author-date", "es")
    assert runs_text(bib.cite([CitationItem("smith2020")])) == (
        "(Smith y Doe 2020)"
    )


def test_in_text_author_date_without_a_locator() -> None:
    apa = _bib("apa")
    assert runs_text(apa.cite([CitationItem("smith2020")], in_text=True)) == (
        "Smith & Doe (2020)"
    )


STANDARDS = parse_bibtex(
    r"""
@standard{full, author = {Smith, John}, title = {Seismic Code},
  howpublished = {Technical Standard}, organization = {BSI}, year = {2019},
  url = {https://x.org}}
@standard{no_container, title = {Seismic Code}, organization = {ACI},
  year = {2019}}
@standard{no_author, author = {Smith, John}, title = {Seismic Code},
  year = {2019}}
@standard{no_year, title = {Seismic Code}, organization = {BSI}}
@standard{title_only, title = {Seismic Code}}
"""
)


def _standards(*keys: str) -> dict[str, str]:
    bib = Bibliography(STANDARDS, "ieee", "en")
    bib.register(keys)
    return {r.key: runs_text(r.runs) for r in bib.rows()}


def test_complete_standard_entry_has_its_exact_string() -> None:
    assert _standards("full")["full"] == (
        "J. Smith, “Seismic code,” Technical Standard, BSI, 2019. "
        "[Online]. Available at: https://x.org."
    )


def test_absent_fields_leave_no_separator_behind() -> None:
    rows = _standards("no_container", "no_author", "no_year", "title_only")
    assert rows["no_container"] == "“Seismic code,” ACI, 2019."
    assert rows["no_author"] == "J. Smith, “Seismic code,” 2019."
    assert rows["no_year"] == "“Seismic code,” BSI."
    assert rows["title_only"] == "“Seismic code.”"
    for text in rows.values():
        assert ", ," not in text
        assert ",," not in text
        assert "  " not in text
