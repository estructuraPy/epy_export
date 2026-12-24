"""What the dispatcher refuses, and what it lets through."""

from __future__ import annotations

from pathlib import Path

import pytest

from epy_export import (
    DOCUMENT_TYPES,
    ENGINES,
    BackendUnavailableError,
    RenderOptions,
    appearances,
    engine,
    render,
)
from epy_export.epy_suite_connect._adapters import _adapter


@pytest.fixture
def source(tmp_path: Path) -> Path:
    path = tmp_path / "doc.md"
    path.write_text("# Title\n\ntext\n", encoding="utf-8")
    return path


def test_a_format_the_engine_cannot_make_is_refused_by_name(
    source: Path, tmp_path: Path
) -> None:
    # Refused, never skipped: silently producing two of three requested
    # files is how a caller comes to believe it has a .docx it never got.
    with pytest.raises(ValueError) as raised:
        render(
            source, tmp_path, engine_id="slides", formats=("docx",)
        )
    message = str(raised.value)
    assert "docx" in message
    assert "pptx" in message


def test_no_format_at_all_is_refused(source: Path, tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        render(source, tmp_path, engine_id="reports", formats=())


def test_a_missing_source_is_refused_before_anything_is_imported(
    tmp_path: Path,
) -> None:
    with pytest.raises(ValueError, match="not a file"):
        render(
            tmp_path / "absent.md",
            tmp_path,
            engine_id="reports",
            formats=("pdf",),
        )


def test_an_option_another_engine_reads_is_refused_by_name(
    source: Path, tmp_path: Path
) -> None:
    # A journal profile passed to ePy Reports used to be dropped in
    # silence, so a caller who believed they had asked for a journal
    # draft received a report and no signal.
    with pytest.raises(ValueError) as raised:
        render(
            source,
            tmp_path,
            engine_id="reports",
            formats=("pdf",),
            options=RenderOptions(journal_id="jse"),
        )
    message = str(raised.value)
    assert "journal_id" in message
    assert "papers" in message


def test_an_option_this_engine_does_read_is_accepted(
    source: Path, tmp_path: Path
) -> None:
    # The control. Without it, refusing every option satisfies the test
    # above and no caller can set anything.
    assert "appearance" in _adapter.understood_by("reports")
    assert "author" in _adapter.understood_by("docs")
    assert "journal_id" in _adapter.understood_by("papers")


def test_a_misspelled_appearance_is_refused(
    source: Path, tmp_path: Path
) -> None:
    # It otherwise reaches the engine, which falls back to its own
    # default, and the document arrives looking almost right.
    with pytest.raises(ValueError, match="corporat"):
        render(
            source,
            tmp_path,
            engine_id="reports",
            formats=("pdf",),
            options=RenderOptions(appearance="corporat"),
        )


def test_the_retired_quotation_appearance_is_refused(
    source: Path, tmp_path: Path
) -> None:
    # Retired 2026-12-14 with no alias: refused exactly like any unknown id.
    with pytest.raises(
        ValueError, match="no appearance 'quotation'"
    ) as raised:
        render(
            source,
            tmp_path,
            engine_id="reports",
            formats=("pdf",),
            options=RenderOptions(appearance="quotation"),
        )
    assert "quotation" not in str(raised.value).split("offers: ")[1]


def test_an_appearance_is_not_let_through_when_its_owner_cannot_be_asked(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # A name that cannot be verified is not a name that is accepted.
    def unreachable() -> tuple[str, ...]:
        raise BackendUnavailableError("epy_docs is not installed")

    monkeypatch.setattr(_adapter, "appearances", unreachable)

    with pytest.raises(BackendUnavailableError, match="epy_docs"):
        render(
            source,
            tmp_path,
            engine_id="reports",
            formats=("pdf",),
            options=RenderOptions(appearance="corporate"),
        )


def test_an_absent_engine_is_named_with_what_to_install(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(_adapter, "available", lambda _id: False)
    with pytest.raises(_adapter.BackendUnavailableError) as raised:
        render(source, tmp_path, engine_id="reports", formats=("pdf",))
    assert "epy_reports" in str(raised.value)


def test_papers_refuses_to_invent_a_journal(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Measured: an empty id reaches profile("") and comes back as a bare
    # KeyError: '', which tells the reader nothing about what they did
    # not choose.
    #
    # The engine is reported available so the call reaches the adapter
    # at all. Without that this asserted only that ePy Papers is not
    # installed -- true on every runner, and nothing to do with the
    # refusal under test. The adapter validates the journal BEFORE it
    # loads the backend, so no stand-in for the application is needed.
    monkeypatch.setattr(_adapter, "available", lambda _id: True)
    with pytest.raises(ValueError, match="journal"):
        render(source, tmp_path, engine_id="papers", formats=("pdf",))


def test_every_engine_has_exactly_one_adapter() -> None:
    from epy_export import engine_ids

    assert set(_adapter._ADAPTERS) == set(engine_ids())


class _FakeAdapter:
    """A stand-in engine adapter whose ``emit`` is scripted per test."""

    def __init__(self, write: bool) -> None:
        self._write = write
        self.calls: list[object] = []

    def understands(self) -> tuple[str, ...]:
        return ()

    def emit(self, spec, source, target, fmt, opts) -> None:
        self.calls.append(target)
        if self._write:
            target.write_text("x", encoding="utf-8")


def test_a_successful_render_returns_every_produced_path(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Every other test in this file exercises a refusal; epy_reports
    # itself is not installed here, so the success path through a real
    # adapter is exercised with a stand-in that actually writes the
    # target -- proving render() collects and returns it.
    monkeypatch.setattr(_adapter, "available", lambda _id: True)
    fake = _FakeAdapter(write=True)
    monkeypatch.setitem(_adapter._ADAPTERS, "reports", fake)

    result = render(source, tmp_path, engine_id="reports", formats=("pdf",))

    assert result == fake.calls
    assert result[0].is_file()


def test_a_reported_success_that_wrote_nothing_is_refused(
    source: Path, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    # The paired case: an engine can return normally and still have
    # produced nothing -- the file-exists check is what catches that,
    # not the adapter's own return value.
    monkeypatch.setattr(_adapter, "available", lambda _id: True)
    fake = _FakeAdapter(write=False)
    monkeypatch.setitem(_adapter._ADAPTERS, "reports", fake)

    with pytest.raises(_adapter.BackendUnavailableError, match="wrote no"):
        render(source, tmp_path, engine_id="reports", formats=("pdf",))


class _ReadsAppearance(_FakeAdapter):
    """A stand-in adapter that, like the real ones, reads ``appearance``."""

    def understands(self) -> tuple[str, ...]:
        return ("appearance",)


FORMATS_BY_ENGINE = [
    (spec.engine_id, fmt)
    for spec in ENGINES
    if spec.engine_id != "docs"
    for fmt in spec.formats
]


@pytest.mark.parametrize(("engine_id", "fmt"), FORMATS_BY_ENGINE)
def test_each_format_of_each_engine_is_emitted_to_its_own_file(
    engine_id: str,
    fmt: str,
    source: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(_adapter, "available", lambda _id: True)
    fake = _FakeAdapter(write=True)
    monkeypatch.setitem(_adapter._ADAPTERS, engine_id, fake)

    (produced,) = render(source, tmp_path, engine_id=engine_id, formats=(fmt,))

    assert produced == tmp_path / f"doc.{fmt}"
    assert fake.calls == [produced]


@pytest.mark.parametrize(
    ("engine_id", "refused"),
    [
        (spec.engine_id, fmt)
        for spec in ENGINES
        for fmt in ("pdf", "docx", "html", "pptx", "epub")
        if fmt not in spec.formats
    ],
)
def test_a_format_outside_each_engines_set_is_refused_by_name(
    engine_id: str, refused: str, source: Path, tmp_path: Path
) -> None:
    with pytest.raises(ValueError) as raised:
        render(source, tmp_path, engine_id=engine_id, formats=(refused,))

    assert refused in str(raised.value)
    for offered in engine(engine_id).formats:
        assert offered in str(raised.value)


@pytest.mark.parametrize("appearance", appearances())
@pytest.mark.parametrize("engine_id", ["reports", "slides", "docs"])
def test_every_layout_id_is_accepted_by_every_themed_engine(
    engine_id: str,
    appearance: str,
    source: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[RenderOptions] = []
    monkeypatch.setattr(_adapter, "available", lambda _id: True)
    fake = _ReadsAppearance(write=True)
    if engine_id != "docs":
        monkeypatch.setitem(_adapter._ADAPTERS, engine_id, fake)
    monkeypatch.setattr(
        _adapter._docs,
        "emit_all",
        lambda spec, src, out, formats, opts, **_kw: seen.append(opts) or [],
    )

    render(
        source,
        tmp_path,
        engine_id=engine_id,
        formats=("pdf",),
        options=RenderOptions(appearance=appearance),
    )

    if engine_id == "docs":
        assert [o.appearance for o in seen] == [appearance]
    else:
        assert fake.calls


@pytest.mark.parametrize("document_type", DOCUMENT_TYPES)
def test_every_document_type_reaches_the_docs_adapter(
    document_type: str,
    source: Path,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen: list[str | None] = []
    monkeypatch.setattr(_adapter, "available", lambda _id: True)
    monkeypatch.setattr(
        _adapter._docs,
        "emit_all",
        lambda spec, src, out, formats, opts, document_type=None: (
            seen.append(document_type) or []
        ),
    )

    render(
        source,
        tmp_path,
        engine_id="docs",
        formats=("pdf",),
        options=RenderOptions(document_type=document_type),
    )

    assert seen == [document_type]


def test_installed_lists_exactly_the_engines_that_are_reachable(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    reachable = {"reports", "docs"}
    monkeypatch.setattr(_adapter, "available", lambda i: i in reachable)

    found = _adapter.installed()

    assert set(found) == reachable
    offered = tuple(e.engine_id for e in ENGINES if e.engine_id in reachable)
    assert found == offered
