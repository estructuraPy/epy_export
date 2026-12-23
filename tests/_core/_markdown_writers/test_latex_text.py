"""LaTeX escaping and image sizes."""

from __future__ import annotations

from epy_export._core._markdown_writers._latex_text import (
    escape,
    escape_url,
    image_options,
)


def test_specials_are_escaped_and_typography_is_mapped() -> None:
    assert escape(r"a_b & 5% #1 {x} $y$ ^ ~ \ < > |") == (
        r"a\_b \& 5\% \#1 \{x\} \$y\$ \^{} \textasciitilde{} "
        r"\textbackslash{} \textless{} \textgreater{} \textbar{}"
    )
    text = "\u201cq\u201d \u2018s\u2019 a\u2014b\u2013c\u2026\u00a0"
    assert escape(text) == ("``q'' `s' a---b--c\\ldots{}~")


def test_urls_escape_percent_and_hash_only() -> None:
    assert escape_url("http://a/b%20c#d_e") == r"http://a/b\%20c\#d_e"


def test_an_image_without_size_fits_the_page() -> None:
    assert image_options(None, None) == (
        r"width=\linewidth,height=\textheight,keepaspectratio"
    )


def test_sizes_convert_by_unit() -> None:
    assert image_options("50%", None) == r"width=0.5\linewidth"
    assert image_options(None, "50%") == r"height=0.5\textheight"
    assert image_options("96px", "2cm") == "width=1in,height=2cm"
    assert image_options("96", None) == "width=1in"
    assert image_options("3in", "10pt") == "width=3in,height=10pt"


def test_an_unknown_size_is_ignored() -> None:
    assert image_options("wide", "tall") == (
        r"width=\linewidth,height=\textheight,keepaspectratio"
    )
