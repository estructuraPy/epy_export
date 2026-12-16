"""The shared reconcile view, offscreen, on a stand-in reconciliation plan."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import pytest

from epy_export._core._runtime import pin_system_icu

pin_system_icu()

from PySide6.QtWidgets import (  # noqa: E402
    QApplication,
    QPlainTextEdit,
    QRadioButton,
)

from epy_export._ui import reconcile_dialog as rd  # noqa: E402


@dataclass
class Clash:
    unit: str
    kind: str
    values: dict[str, str | None]
    digests: dict[str, str | None]
    has_base: bool = False
    base: str | None = None
    path: list[str] | None = None
    resolution: Any = None


class Plan:
    """What the dialog reads of a ReconcilePlan, and records on resolve."""

    def __init__(self, clashes: list[Clash]) -> None:
        self.clashes = clashes
        self.resolved: dict[str, tuple[str, Any]] = {}

    def labels(self) -> list[str]:
        return ["ana", "luis"]

    def resolve(self, unit: str, choice: str, *, manual: Any = None) -> None:
        self.resolved[unit] = (choice, manual)


def _plan() -> Plan:
    return Plan(
        [
            Clash(
                "a.title",
                "value",
                {"ana": "One", "luis": "Two"},
                {"ana": "d1", "luis": "d2"},
                has_base=True,
                base="Zero",
                path=["a", "title"],
            ),
            Clash(
                "b.note",
                "deleted_vs_modified",
                {"ana": None, "luis": "kept"},
                {"ana": None, "luis": "d3"},
            ),
        ]
    )


@pytest.fixture(scope="module", autouse=True)
def qt_app():
    return QApplication.instance() or QApplication([])


@pytest.fixture
def dialog():
    plan = _plan()
    box = rd.ReconcileDialog(plan, language="en")
    yield box
    box.deleteLater()


def test_every_clash_starts_undecided_and_cannot_be_applied(dialog) -> None:
    assert dialog.pending() == ["a.title", "b.note"]
    assert dialog.choices() == {}
    assert dialog.can_apply() is False
    assert dialog.status() == "Pending: 2"
    assert dialog._list.item(0).text() == "a.title [open]"


def test_the_offered_choices_follow_the_plan(dialog) -> None:
    assert dialog.offered("a.title") == [
        "ana",
        "luis",
        "base",
        "both",
        "manual",
    ]
    assert dialog.offered("b.note") == ["ana", "luis", "manual"]


def test_an_unknown_unit_or_choice_is_refused_by_name(dialog) -> None:
    with pytest.raises(rd.ReconcileError, match="'zzz'"):
        dialog.offered("zzz")
    with pytest.raises(rd.ReconcileError, match="'base' is not offered"):
        dialog.choose("b.note", "base")
    with pytest.raises(rd.ReconcileError, match="needs a text"):
        dialog.choose("b.note", "manual", "  ")
    with pytest.raises(rd.ReconcileError, match="not valid JSON"):
        dialog.choose("a.title", "manual", "{oops")
    assert dialog.choices() == {}


def test_accepting_hands_each_choice_to_the_plan(dialog) -> None:
    dialog.choose("a.title", "base")
    assert dialog.status() == "Pending: 1"
    assert dialog._list.item(0).text() == "a.title [decided]"
    dialog.accept()
    assert dialog._plan.resolved == {}
    dialog.choose("b.note", "luis")
    assert dialog.can_apply() is True
    assert dialog.status() == "Every clash has a choice."
    dialog.accept()
    assert dialog._plan.resolved == {
        "a.title": ("base", None),
        "b.note": ("luis", None),
    }
    assert dialog.result() == 1


def test_a_manual_value_is_json_for_a_path_and_text_otherwise(dialog) -> None:
    dialog.choose("a.title", "manual", '{"x": 1}')
    dialog.choose("b.note", "manual", "plain text")
    dialog.accept()
    assert dialog._plan.resolved["a.title"] == ("manual", {"x": 1})
    assert dialog._plan.resolved["b.note"] == ("manual", "plain text")


def _texts(dialog) -> list[str]:
    """Return the read-only texts now laid out in the detail pane."""
    layout = dialog._detail_layout
    widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
    return [w.toPlainText() for w in widgets if isinstance(w, QPlainTextEdit)]


def test_the_detail_shows_each_side_the_ancestor_and_the_options(
    dialog,
) -> None:
    assert _texts(dialog)[:3] == ["One", "Two", "Zero"]
    assert [r.text() for r in _radios(dialog)] == [
        "Keep the version of ana",
        "Keep the version of luis",
        "Keep the common ancestor",
        "Keep both",
        "Write the value",
    ]
    dialog._list.setCurrentRow(1)
    assert _texts(dialog)[:2] == ["(absent)", "kept"]


def test_clicking_an_option_records_the_choice(dialog) -> None:
    _radios(dialog)[1].setChecked(True)
    assert dialog.choices() == {"a.title": "luis"}
    _radios(dialog)[0].setChecked(True)
    assert dialog.choices() == {"a.title": "ana"}


def _radios(dialog) -> list[QRadioButton]:
    layout = dialog._detail_layout
    widgets = [layout.itemAt(i).widget() for i in range(layout.count())]
    return [w for w in widgets if isinstance(w, QRadioButton)]


def test_the_manual_option_needs_text_and_follows_the_editor(dialog) -> None:
    manual = _radios(dialog)[4]
    manual.setChecked(True)
    assert dialog.choices() == {}
    dialog._manual_edit.setPlainText("[1, 2]")
    assert dialog.choices() == {"a.title": "manual"}
    dialog._manual_edit.setPlainText("")
    assert dialog.choices() == {}
    dialog._manual_edit.setPlainText("{bad")
    assert dialog.can_apply() is False
    assert "not valid JSON" in dialog.status()


def test_typing_before_choosing_manual_records_nothing(dialog) -> None:
    dialog._manual_edit.setPlainText("[1]")
    assert dialog.choices() == {}
    _radios(dialog)[4].setChecked(True)
    assert dialog.choices() == {"a.title": "manual"}


def test_a_refused_click_is_shown_not_swallowed(dialog) -> None:
    dialog._try_choose("b.note", "base", None)
    assert "'base' is not offered" in dialog.status()
    assert dialog.can_apply() is False


def test_labels_are_spanish_on_request() -> None:
    box = rd.ReconcileDialog(_plan(), language="es")
    try:
        assert box.windowTitle() == "Conciliar versiones"
        assert box.status() == "Pendientes: 2"
    finally:
        box.deleteLater()


def test_an_unknown_language_is_refused_by_name() -> None:
    with pytest.raises(rd.ReconcileError, match="'fr'"):
        rd.ReconcileDialog(_plan(), language="fr")


def test_a_plan_without_clashes_is_ready_at_once() -> None:
    box = rd.ReconcileDialog(Plan([]), language="en")
    try:
        assert box.can_apply() is True
        assert box._detail_layout.count() == 0
    finally:
        box.deleteLater()


def test_showing_no_row_clears_the_detail(dialog) -> None:
    dialog._show(-1)
    assert dialog._detail_layout.count() == 0
