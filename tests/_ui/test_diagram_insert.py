"""The insert-diagram dialog: kinds, samples, validation, preview, block."""

from __future__ import annotations

from typing import Any, cast

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from PySide6.QtWidgets import QTextBrowser  # noqa: E402

from epy_export._core._markdown_writers._diagrams import (  # noqa: E402
    DiagramError,
)
from epy_export._ui import diagram_insert as di  # noqa: E402


class Owner:
    def diagram_kinds(self) -> tuple[str, ...]:
        return ("flowchart", "timeline")

    def diagram_kind_name(self, kind: str, language: str) -> str:
        names = {"flowchart": ("Flowchart", "Diagrama de flujo")}
        return names.get(kind, (kind, kind))[language == "es"]

    def diagram_sample(self, kind: str, language: str) -> str:
        return f"{kind} sample"

    def diagram_kind_of(self, source: str) -> str:
        for kind in self.diagram_kinds():
            if source.startswith(kind):
                return kind
        raise DiagramError(f"the source opens as no kind: {source!r}")

    def diagram_validate(self, kind: str, source: str) -> None:
        if "bad" in source:
            raise DiagramError("token 'bad' is not allowed")

    def diagram_html(
        self, kind: str, source: str, identity_id: str, language: str
    ) -> str:
        return f"<p>{kind}|{identity_id}|{language}|{source}</p>"


def _owner(kind: type[Owner] = Owner) -> Any:
    """A stand-in owner: the dialog reads only the diagram verbs."""
    return kind()


class EmptyOwner(Owner):
    def diagram_kinds(self) -> tuple[str, ...]:
        return ()


def _text(dialog: di.DiagramInsertDialog) -> str:
    return cast(QTextBrowser, dialog._view).toPlainText()


@pytest.fixture(scope="module", autouse=True)
def qt_app(qt_session_app):
    return qt_session_app


def _dialog(**options) -> di.DiagramInsertDialog:
    options.setdefault("view_factory", QTextBrowser)
    return di.DiagramInsertDialog(
        _owner(), language="es", identity_id="academic", **options
    )


def test_the_picker_lists_the_owners_kinds_in_the_language() -> None:
    dialog = _dialog()
    names = [dialog._kinds.itemText(i) for i in range(2)]

    assert names == ["Diagrama de flujo", "timeline"]
    assert dialog.kind() == "flowchart"
    assert dialog.windowTitle() == "Insertar diagrama"
    english = di.DiagramInsertDialog(
        _owner(), language="en", identity_id="x", view_factory=QTextBrowser
    )
    assert english._kinds.itemText(0) == "Flowchart"
    assert english.windowTitle() == "Insert diagram"


def test_the_editor_starts_from_the_sample_and_previews_it() -> None:
    dialog = _dialog()

    assert dialog.source() == "flowchart sample"
    assert "flowchart|academic|es|flowchart sample" in (
        _text(dialog)
    )
    assert dialog.can_insert()
    assert dialog.status() == "El diagrama es válido."


def test_a_starting_kind_is_selected() -> None:
    dialog = _dialog(kind="timeline")

    assert dialog.kind() == "timeline"
    assert dialog.source() == "timeline sample"


def test_switching_kind_replaces_a_sample_but_keeps_typed_text() -> None:
    dialog = _dialog()
    dialog._kinds.setCurrentIndex(1)
    assert dialog.source() == "timeline sample"

    dialog.set_source("my own text")
    dialog._kinds.setCurrentIndex(0)
    assert dialog.source() == "my own text"

    dialog.set_source("")
    dialog._kinds.setCurrentIndex(1)
    assert dialog.source() == "timeline sample"


def test_a_bad_source_blocks_insertion_and_keeps_the_last_preview() -> None:
    dialog = _dialog()
    good = _text(dialog)

    dialog.set_source("bad")

    assert not dialog.can_insert()
    assert dialog.status() == "token 'bad' is not allowed"
    assert _text(dialog) == good
    with pytest.raises(DiagramError, match="not allowed"):
        dialog.markdown()
    seen: list[str] = []
    dialog.inserted.connect(seen.append)
    dialog.accept()
    assert seen == []
    assert dialog.result() == 0


def test_accepting_emits_the_fenced_block() -> None:
    dialog = _dialog()
    dialog.set_source("a --> b")
    seen: list[str] = []
    dialog.inserted.connect(seen.append)

    assert dialog.markdown() == "```diagram flowchart\na --> b\n```\n"
    dialog.accept()

    assert seen == ["```diagram flowchart\na --> b\n```\n"]
    assert dialog.result() == 1


def test_unknown_language_kind_and_an_empty_owner_are_refused() -> None:
    with pytest.raises(DiagramError, match="'fr'"):
        di.DiagramInsertDialog(
            _owner(), language="fr", identity_id="x", view_factory=QTextBrowser
        )
    with pytest.raises(DiagramError, match="'pie'"):
        _dialog(kind="pie")
    with pytest.raises(DiagramError, match="no diagram kind"):
        di.DiagramInsertDialog(
            _owner(EmptyOwner),
            language="en",
            identity_id="x",
            view_factory=QTextBrowser,
        )


def test_the_default_preview_is_the_web_engine_view() -> None:
    from PySide6.QtWebEngineWidgets import QWebEngineView

    dialog = di.DiagramInsertDialog(
        _owner(), language="en", identity_id="academic"
    )

    assert isinstance(dialog._view, QWebEngineView)
    dialog.deleteLater()


def test_typing_a_source_of_another_kind_selects_that_kind() -> None:
    dialog = _dialog()
    assert dialog.kind() == "flowchart"

    dialog.set_source("timeline\n  2020 : start")

    assert dialog.kind() == "timeline"
    assert dialog.source() == "timeline\n  2020 : start"
    assert dialog.can_insert()


def test_typing_a_source_of_the_chosen_kind_keeps_the_selection() -> None:
    dialog = _dialog()
    assert dialog.kind() == "flowchart"

    dialog.set_source("flowchart LR\n  a --> b")

    assert dialog.kind() == "flowchart"
    assert dialog.source() == "flowchart LR\n  a --> b"


def test_a_source_the_owner_cannot_place_keeps_the_chosen_kind() -> None:
    dialog = _dialog(kind="timeline")

    dialog.set_source("a --> b")

    assert dialog.kind() == "timeline"
    assert dialog.source() == "a --> b"


def test_the_owner_kinds_include_class_er_and_pie_with_samples() -> None:
    from epy_export.epy_suite_connect import diagram_owner

    owner = diagram_owner()
    kinds = owner.diagram_kinds()
    assert len(kinds) == 11
    assert {"class", "er", "pie"} <= set(kinds)
    for language in ("es", "en"):
        dialog = di.DiagramInsertDialog(
            owner,
            language=language,
            identity_id="academic",
            view_factory=QTextBrowser,
        )
        listed = [dialog._kinds.itemData(i) for i in range(len(kinds))]
        assert listed == list(kinds)
        for kind in ("class", "er", "pie"):
            index = dialog._kinds.findData(kind)
            name = dialog._kinds.itemText(index)
            assert name == owner.diagram_kind_name(kind, language)
            assert name and name != kind
            dialog._kinds.setCurrentIndex(index)
            assert dialog.source() == owner.diagram_sample(kind, language)
            assert owner.diagram_kind_of(dialog.source()) == kind
            assert dialog.kind() == kind
            assert dialog.can_insert()
