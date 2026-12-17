"""Section numbers on headings."""

from __future__ import annotations

from epy_export._core._mdhtml import markdown_to_html


def test_headings_are_numbered_by_level() -> None:
    html = markdown_to_html(
        "# A\n\n## B\n\n## C\n\n# D\n\n### E\n",
        section_divs=False,
        number_sections=True,
    )
    for number in ("1", "1.1", "1.2", "2", "2.0.1"):
        assert (
            f'<span class="header-section-number">{number}</span>' in html
        )


def test_unnumbered_headings_do_not_count() -> None:
    html = markdown_to_html(
        "# A {.unnumbered}\n\n# B\n", section_divs=False, number_sections=True
    )
    assert html.count("header-section-number") == 1
    assert '<span class="header-section-number">1</span> B' in html


def test_numbering_is_off_by_default() -> None:
    assert "header-section-number" not in markdown_to_html("# A\n")
