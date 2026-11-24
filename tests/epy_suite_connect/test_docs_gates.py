"""The ePy Docs adapter's gates: safe glyphs, headings and PDF defects.

``emit_all`` runs these before and after the render. The render itself
is covered in ``test_docs_out_of_process.py``; this file exercises the
refusals directly, plus the two source-reading branches of ``_job`` that
only a front-matter block or an unreadable file reaches.
"""

from __future__ import annotations

import sys
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from epy_export.epy_suite_connect._adapters import _docs
from epy_export.epy_suite_connect._contract._engine import RenderOptions

OPTS = RenderOptions(appearance="corporate", language="es")


def _job(source: Path, output_dir: Path) -> dict[str, Any]:
    """Build the job for one source with every optional field empty."""
    return _docs._job(
        source,
        output_dir,
        ("html",),
        OPTS,
        document_type="report",
        title=None,
        client=None,
        footer="",
        bibliography=None,
        csl=None,
    )


def test_an_unsafe_glyph_is_refused_and_named(tmp_path: Path) -> None:
    source = tmp_path / "doc.md"
    source.write_text("# Title\n\n✓ done\n", encoding="utf-8")
    with pytest.raises(_docs.RenderFailedError, match="unsafe glyphs"):
        _docs.refuse_unsafe_source(source)


def test_an_unreadable_source_has_no_glyph_to_judge(tmp_path: Path) -> None:
    _docs.refuse_unsafe_source(tmp_path / "absent.md")


def test_a_clean_source_passes_the_glyph_gate(tmp_path: Path) -> None:
    source = tmp_path / "doc.md"
    source.write_text("# Title\n\nplain text\n", encoding="utf-8")
    _docs.refuse_unsafe_source(source)


def test_an_empty_heading_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "doc.md"
    source.write_text(
        "# Title\n\nbody\n\n## Empty\n## Next\n\nbody\n",
        encoding="utf-8",
    )
    with pytest.raises(_docs.RenderFailedError, match="empty heading"):
        _docs.refuse_empty_headings(source)


def test_a_manually_numbered_heading_is_refused(tmp_path: Path) -> None:
    source = tmp_path / "doc.md"
    source.write_text(
        "# Title\n\nbody\n\n## 1.2 Section\n\nbody\n",
        encoding="utf-8",
    )
    with pytest.raises(
        _docs.RenderFailedError, match="manual heading number"
    ):
        _docs.refuse_empty_headings(source)


def test_an_unreadable_source_has_no_heading_to_judge(tmp_path: Path) -> None:
    _docs.refuse_empty_headings(tmp_path / "absent.md")


def _pdf(tmp_path: Path) -> Path:
    path = tmp_path / "doc.pdf"
    path.write_bytes(b"%PDF-1.4\n%stand-in\n")
    return path


def _reader(monkeypatch: pytest.MonkeyPatch, text: str) -> None:
    """Install a pypdf stand-in whose pages extract ``text``."""

    class _Page:
        def extract_text(self) -> str:
            return text

    class _Reader:
        def __init__(self, _path: str) -> None:
            self.pages = [_Page()]

    monkeypatch.setitem(
        sys.modules, "pypdf", SimpleNamespace(PdfReader=_Reader)
    )


def test_a_non_pdf_is_left_alone(tmp_path: Path) -> None:
    path = tmp_path / "doc.pdf"
    path.write_bytes(b"not a pdf")
    _docs.refuse_pdf_defects(path)


def test_an_unreadable_pdf_is_left_to_the_renderer(tmp_path: Path) -> None:
    _docs.refuse_pdf_defects(tmp_path / "absent.pdf")


def test_without_pypdf_there_is_nothing_to_inspect(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(sys.modules, "pypdf", None)
    _docs.refuse_pdf_defects(_pdf(tmp_path))


def test_a_clean_pdf_passes(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _reader(monkeypatch, "clean text")
    _docs.refuse_pdf_defects(_pdf(tmp_path))


def test_an_unresolved_reference_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _reader(monkeypatch, "see section ??")
    with pytest.raises(
        _docs.RenderFailedError, match="unresolved cross-reference"
    ):
        _docs.refuse_pdf_defects(_pdf(tmp_path))


@pytest.mark.parametrize("glyph", ["□", "\ufffd"])
def test_a_replacement_glyph_is_refused(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, glyph: str
) -> None:
    _reader(monkeypatch, f"text {glyph} text")
    with pytest.raises(
        _docs.RenderFailedError, match="replacement glyph"
    ):
        _docs.refuse_pdf_defects(_pdf(tmp_path))


def test_an_unreadable_pdf_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    def _broken(_path: str) -> None:
        raise ValueError("startxref missing")

    monkeypatch.setitem(
        sys.modules, "pypdf", SimpleNamespace(PdfReader=_broken)
    )
    with pytest.raises(_docs.RenderFailedError, match="cannot be read"):
        _docs.refuse_pdf_defects(_pdf(tmp_path))


def test_front_matter_is_stripped_into_a_staged_copy(tmp_path: Path) -> None:
    source = tmp_path / "doc.md"
    source.write_text(
        "---\ntitle: A report\n---\n# Body\n", encoding="utf-8"
    )
    job = _job(source, tmp_path)
    steps = dict(job["steps"])
    staged = Path(steps["add_markdown_file"]["file_path"])
    assert staged != source
    assert staged.parent.name == "_staged"
    body = staged.read_text(encoding="utf-8")
    assert "title: A report" not in body
    assert "# Body" in body


def test_an_unreadable_source_still_builds_a_job(tmp_path: Path) -> None:
    source = tmp_path / "absent.md"
    job = _job(source, tmp_path)
    steps = dict(job["steps"])
    assert steps["add_markdown_file"]["file_path"] == str(source)
    assert not (tmp_path / "_staged").exists()
