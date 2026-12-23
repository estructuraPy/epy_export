"""LaTeX to OMML conversion."""

from __future__ import annotations

import pytest
from docx.oxml.xmlchemy import serialize_for_reading

from epy_export._core._markdown_writers._docx_omml import latex_to_omml


def _xml(latex: str, *, display: bool = False) -> str:
    return serialize_for_reading(latex_to_omml(latex, display=display))


def test_inline_and_display_wrappers() -> None:
    assert _xml("x").lstrip().startswith("<m:oMath")
    assert "oMathPara" not in _xml("x")
    assert "<m:oMathPara" in _xml("x", display=True)


@pytest.mark.parametrize(
    ("latex", "tag"),
    [
        (r"\frac{a}{b}", "<m:f>"),
        (r"\dfrac{a}{b}", "<m:f>"),
        (r"\sqrt{x}", "<m:rad>"),
        (r"\sqrt[3]{x}", "<m:rad>"),
        (r"x^2", "<m:sSup>"),
        (r"x_i", "<m:sSub>"),
        (r"x_i^2", "<m:sSubSup>"),
        (r"\sum_{i=1}^{n} i", "<m:nary>"),
        (r"\int f", "<m:nary>"),
        (r"\hat{x}", "<m:acc>"),
        (r"\left( a \right)", "<m:d>"),
        (r"\left. a \right|", "<m:d>"),
        (r"\left\{ a \right\}", "<m:d>"),
        (r"\begin{pmatrix} a & b \\ c & d \end{pmatrix}", "<m:m>"),
        (r"\begin{matrix} a & b \end{matrix}", "<m:m>"),
        (r"\begin{cases} a \\ b \end{cases}", "<m:eqArr>"),
        (r"\begin{aligned} a &= b \\ c &= d \end{aligned}", "<m:eqArr>"),
    ],
)
def test_structures(latex: str, tag: str) -> None:
    assert tag in _xml(latex)


def test_symbols_functions_and_spaces() -> None:
    xml = _xml(r"\alpha \sin x \quad y")
    assert "\u03b1" in xml
    assert "sin" in xml


def test_styles_and_blackboard_bold() -> None:
    xml = _xml(r"\mathbb{R} \mathrm{ab} \text{cd} \mathbf{x} \mathcal{F}")
    assert "\u211d" in xml
    assert "ab" in xml
    assert "cd" in xml


def test_primes_tags_and_display_style_commands() -> None:
    xml = _xml(r"f' \displaystyle x \limits \tag{1}")
    assert "\u2032" in xml
    assert "tag" not in xml
    assert "(1)" not in xml


def test_unknown_commands_stay_literal() -> None:
    assert r"\nosuchcommand" in _xml(r"\nosuchcommand")


def test_unbalanced_input_does_not_crash() -> None:
    assert "<m:oMath" in _xml("{a")
    assert "<m:oMath" in _xml("}")
    assert "<m:oMath" in _xml(r"\frac{a}")
    assert "<m:oMath" in _xml(r"\left( a")
    assert "<m:oMath" in _xml(r"\begin{matrix} a")
    assert "<m:oMath" in _xml(r"\sqrt[3")
    assert "<m:oMath" in _xml("x^")


def test_nested_styles_replace_each_other() -> None:
    xml = _xml(r"\mathbf{\mathit{x}}")
    assert xml.count("<m:sty") == 1


def test_raw_groups_and_stray_markers() -> None:
    assert "<m:t>x</m:t>" in _xml(r"\text x")
    assert "<m:t>ab</m:t>" in _xml(r"\text{ab")
    assert "a{b}c" in _xml(r"\text{a{b}c}").replace(" ", "")
    assert "<m:oMath" in _xml(r"a \right) b")
    assert "<m:oMath" in _xml(r"a & b \\ c")
    assert "<m:oMath" in _xml(r"{a} b")
    assert "<m:oMath" in _xml(r"\frac{a")
    assert "<m:mr>" in _xml(r"\begin{matrix} a \\ \end{matrix}")
