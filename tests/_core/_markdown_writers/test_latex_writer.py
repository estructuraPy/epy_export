"""The token to LaTeX writer."""

from __future__ import annotations

from pathlib import Path

from epy_export._core._markdown_writers._html_reader import citation_setup
from epy_export._core._markdown_writers._latex import markdown_to_latex


def _tex(source: str, **options: object) -> str:
    return markdown_to_latex(source, **options)  # type: ignore[arg-type]


def test_heading_levels_and_unnumbered() -> None:
    out = _tex("# A\n\n## B\n\n###### F\n\n# U {.unnumbered}\n")
    assert "\\section{A}" in out
    assert "\\subsection{B}" in out
    assert "\\subparagraph{F}" in out
    assert "\\section*{U}" in out


def test_inline_formats_and_escapes() -> None:
    out = _tex(
        "*e* **b** `c_d` ~~s~~ H~2~O x^2^ 5% a  \nb<br>c $m_1$ [t]{#anc}"
        " [u]{.cls}\n"
    )
    assert "\\emph{e} \\textbf{b} \\texttt{c\\_d} \\sout{s}" in out
    assert "H\\textsubscript{2}O x\\textsuperscript{2} 5\\%" in out
    assert "a\\\\\nb" in out
    assert "$m_1$" in out
    assert "\\hypertarget{anc}{t}" in out
    assert " u" in out


def test_links_internal_and_external() -> None:
    out = _tex("# H {#h}\n\n[a](http://x.y/z#q) [b](#h)\n")
    assert "\\href{http://x.y/z\\#q}{a}" in out
    assert "\\hyperref[h]{b}" in out


def test_display_math_and_raw_latex() -> None:
    out = _tex(
        "$$x=1$$\n\n```{=latex}\n\\clearpage\n```\n\n"
        "```{=html}\n<b>x</b>\n```\n\n`\\foo`{=latex} `<i>`{=html}\n"
    )
    assert "\\[x=1\\]" in out
    assert "\\clearpage" in out
    assert "<b>" not in out
    assert "\\foo" in out
    assert "<i>" not in out


def test_code_fence_hr_quote_and_page_break() -> None:
    out = _tex(
        "```python\nx = 1\n```\n\n---\n\n> q\n\n"
        '::: page-break\n:::\n\n<div class="page-break"></div>\n\n'
        "<p>drop</p>\n"
    )
    assert (
        "\\begin{Verbatim}[breaklines,breakanywhere]\nx = 1\n\\end{Verbatim}"
        in out
    )
    assert "\\rule{0.5\\linewidth}{0.5pt}" in out
    assert "\\begin{quote}\nq\n\\end{quote}" in out
    assert out.count("\\newpage") == 2
    assert "drop" not in out


def test_div_bodies_and_callout_title_pass_through() -> None:
    out = _tex(
        "::: {.callout-note}\n::: callout-title\nNote\n:::\nBody\n:::\n"
    )
    assert "\\textbf{Note}" in out
    assert "Body" in out


def test_lists_ordered_start_nested_and_tasks() -> None:
    out = _tex("3. a\n4. b\n   1. c\n\n- [x] done\n- [ ] todo\n- [lit] text\n")
    assert "\\setcounter{enumi}{2}" in out
    assert "\\item c" in out
    assert "\\setcounter{enumii}" not in out
    assert "\\item $\\boxtimes$ done" in out
    assert "\\item $\\square$ todo" in out
    assert "\\item {}[lit] text" in out


def test_nested_enumerate_with_a_start_uses_the_second_counter() -> None:
    out = _tex("1. a\n\n   3. c\n")
    assert "\\setcounter{enumii}{2}" in out


def test_definition_list() -> None:
    out = _tex("Term\n: Definition\n")
    assert "\\item[Term]\nDefinition\n\\end{description}" in out


def test_figure_with_label_and_image_resolution(tmp_path: Path) -> None:
    (tmp_path / "f.png").write_bytes(b"x")
    out = _tex(
        "![Cap](f.png){#fig-a width=2cm}\n\n![](missing%20x.png)\n"
        "text ![in](f.png) end\n",
        base_dir=tmp_path,
    )
    assert (tmp_path / "f.png").resolve().as_posix() in out
    assert "\\includegraphics[width=2cm]" in out
    assert "\\caption{Cap}\\label{fig-a}" in out
    assert "\\includegraphics[width=\\linewidth,height=\\textheight," in out
    assert "{missing x.png}" in out


def test_table_with_caption_and_alignment() -> None:
    out = _tex("| a | b | c |\n|:--|:-:|--:|\n| 1 | 2 | 3 |\n\n: Cap\n")
    assert "\\begin{longtable}[]{@{}lcr@{}}" in out
    assert "\\caption{Cap}\\tabularnewline" in out
    assert "a & b & c \\\\\n\\midrule\n\\endhead\n1 & 2 & 3 \\\\" in out


def test_grid_table_uses_fractional_columns() -> None:
    out = _tex(
        "+-----+-------+\n| a   | b     |\n+=====+=======+\n"
        "| 1   | 2     |\n+-----+-------+\n"
    )
    assert "p{\\dimexpr 0.4286\\linewidth-2\\tabcolsep\\relax}" in out
    assert "\\raggedright\\arraybackslash" in out


def test_footnotes_inline_and_block_is_dropped() -> None:
    out = _tex("Text[^1].\n\n[^1]: The note.\n")
    assert "Text\\footnote{The note.}." in out
    assert out.count("The note.") == 1


def test_citations_without_a_setup_stay_literal_and_with_one_resolve(
    tmp_path: Path,
) -> None:
    assert "@k" in _tex("See [@k].\n")
    path = tmp_path / "r.bib"
    path.write_text(
        "@book{k, author={Doe, Jane}, title={Bk_1}, year=2020, "
        "publisher={P}, url={http://u.v/w%20x}}\n",
        encoding="utf-8",
    )
    out = _tex("See [@k].\n", citations=citation_setup(path, "apa", "en"))
    assert "(Doe, 2020)" in out
    assert "\\begin{epyreferences}{1}" in out
    out = _tex("See [@k].\n", citations=citation_setup(path, "ieee", "en"))
    assert "\\item [1] " not in out
    assert "\\item {}[1]" in out


def test_runs_carry_every_format() -> None:
    from epy_export._core._markdown_writers._cite_formatter import Run
    from epy_export._core._markdown_writers._latex_writer import _runs

    out = _runs(
        [Run("a_b", italic=True, bold=True, sup=True, href="http://x/%")]
    )
    assert out == (
        "\\href{http://x/\\%}{\\textsuperscript{\\textbf{\\emph{a\\_b}}}}"
    )


def test_a_grid_table_without_a_header_has_no_midrule() -> None:
    out = _tex("+-----+\n| a   |\n+-----+\n| b   |\n+-----+\n")
    assert "\\midrule" not in out
    assert "a \\\\\nb \\\\" in out


def test_an_absolute_or_missing_image_stays_as_written(tmp_path: Path) -> None:
    absolute = (tmp_path / "x.png").as_posix()
    assert absolute in _tex(f"text ![i]({absolute}) end\n", base_dir=tmp_path)
    assert "{gone.png}" in _tex("text ![i](gone.png) end\n", base_dir=tmp_path)


def test_other_inline_html_is_dropped() -> None:
    assert _tex("a <b>x</b> b\n") == "a x b\n"
