"""The shared reconcile view, offscreen, on a stand-in reconciliation plan."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime
from typing import Any, cast

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from PySide6.QtCore import Qt  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QLineEdit,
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
    doc_path: str | None = None
    blocks: list[int] | None = None
    record: dict[str, str | None] | None = None
    changed_by: dict[str, dict[str, str | None]] = field(default_factory=dict)


class Plan:
    """What the dialog reads of a ReconcilePlan, and records on resolve."""

    def __init__(
        self, clashes: list[Clash], sides: tuple[str, ...] = ("ana", "luis")
    ) -> None:
        self.clashes = clashes
        self._sides = list(sides)
        self.resolved: dict[str, tuple[str, Any]] = {}

    def labels(self) -> list[str]:
        return list(self._sides)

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
def qt_app(qt_session_app):
    return qt_session_app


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
    return [
        w.text() if isinstance(w, QLineEdit) else w.toPlainText()
        for w in widgets
        if isinstance(w, (QLineEdit, QPlainTextEdit))
    ]


def test_the_detail_shows_each_side_the_ancestor_and_the_options(
    dialog,
) -> None:
    assert _texts(dialog)[:3] == ["One", "Two", "Zero"]
    assert [r.text() for r in _radios(dialog)] == [
        "Keep ana",
        "Keep luis",
        "Keep the original",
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
    dialog._manual_edit.setText("[1, 2]")
    assert dialog.choices() == {"a.title": "manual"}
    dialog._manual_edit.setText("")
    assert dialog.choices() == {}
    dialog._manual_edit.setText("{bad")
    assert dialog.can_apply() is False
    assert "not valid JSON" in dialog.status()


def test_typing_before_choosing_manual_records_nothing(dialog) -> None:
    dialog._manual_edit.setText("[1]")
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


def _suite_plan() -> Plan:
    stamp = {
        "author": "Ana", "at": "2026-12-17T10:03:11+00:00", "version": "3",
    }
    return Plan(
        [
            Clash(
                "state:project/model/walls/[W-12]/thickness",
                "modified_both",
                {"mine": "0.20", "theirs": "0.25"},
                {"mine": "d1", "theirs": "d2"},
                has_base=True,
                base="0.15",
                path=["model", "walls", "[W-12]", "thickness"],
                record={"id": "W-12", "name": "Masonry wall W-12"},
                changed_by={
                    "mine": dict(stamp), "theirs": {**stamp, "author": "Eva"},
                },
            ),
            Clash(
                "doc:memoria#3:4",
                "modified_both",
                {"mine": "a", "theirs": "b"},
                {"mine": "d1", "theirs": "d2"},
                doc_path="memoria",
                blocks=[3, 4],
                changed_by={
                    "mine": {"author": None, "at": None, "version": "4"},
                },
            ),
            Clash(
                "doc:nota#7:7",
                "renamed",
                {"mine": "a", "theirs": "b"},
                {"mine": "d1", "theirs": "d2"},
                doc_path="nota",
                blocks=[7],
                changed_by={
                    "mine": {"author": "Eva", "at": None, "version": None},
                },
            ),
            Clash(
                "state:project/x/[Q]/y",
                "added_both",
                {"mine": "a", "theirs": "b"},
                {"mine": "d1", "theirs": "d2"},
                path=["x", "[Q]", "y"],
                record={"id": "Q", "name": None},
            ),
            Clash(
                "state:project/plain/value",
                "added_both",
                {"mine": "a", "theirs": "b"},
                {"mine": "d1", "theirs": "d2"},
                path=["plain", "value"],
                record={"id": "P", "name": None},
            ),
        ],
        ("mine", "theirs"),
    )


@pytest.fixture
def suite_dialog():
    box = rd.ReconcileDialog(_suite_plan(), language="en")
    yield box
    box.deleteLater()


def test_a_clash_is_listed_by_a_human_label_with_the_raw_id_as_tooltip(
    suite_dialog,
) -> None:
    items = [suite_dialog._list.item(i) for i in range(5)]
    assert [i.text() for i in items] == [
        "Element W-12 (Masonry wall W-12): thickness [open]",
        "Document memoria, paragraphs 3 to 4 [open]",
        "Document nota, paragraph 7 [open]",
        "Element Q: y [open]",
        "Element P: plain.value [open]",
    ]
    assert items[0].toolTip() == "state:project/model/walls/[W-12]/thickness"
    assert items[1].toolTip() == "doc:memoria#3:4"


def test_the_kind_is_plain_and_each_side_shows_who_and_when(
    suite_dialog,
) -> None:
    layout = suite_dialog._detail_layout
    labels = [
        layout.itemAt(i).widget().text()
        for i in range(layout.count())
        if hasattr(layout.itemAt(i).widget(), "text")
        and not hasattr(layout.itemAt(i).widget(), "toPlainText")
    ]
    assert labels[0] == "Element W-12 (Masonry wall W-12): thickness"
    assert labels[1] == "Changed on both sides"
    local = (
        datetime.fromisoformat("2026-12-17T10:03:11+00:00")
        .astimezone()
        .strftime("%Y-%m-%d %H:%M")
    )
    assert f"Mine: Ana, {local}, version 3" in labels
    assert f"Theirs: Eva, {local}, version 3" in labels
    assert "Original" in labels


def test_a_side_without_time_or_version_shows_only_its_author(
    suite_dialog,
) -> None:
    suite_dialog._list.setCurrentRow(2)
    layout = suite_dialog._detail_layout
    texts = [
        layout.itemAt(i).widget().text()
        for i in range(layout.count())
        if hasattr(layout.itemAt(i).widget(), "text")
    ]
    assert "Mine: Eva" in texts


def test_an_unrecorded_author_is_said_so(suite_dialog) -> None:
    suite_dialog._list.setCurrentRow(1)
    layout = suite_dialog._detail_layout
    texts = [
        layout.itemAt(i).widget().text()
        for i in range(layout.count())
        if hasattr(layout.itemAt(i).widget(), "text")
    ]
    assert "Mine: author not recorded, version 4" in texts
    assert "Theirs" in texts


def test_the_options_read_keep_mine_theirs_the_original_and_both(
    suite_dialog,
) -> None:
    assert [r.text() for r in _radios(suite_dialog)] == [
        "Keep mine",
        "Keep theirs",
        "Keep the original",
        "Keep both",
        "Write the value",
    ]


def test_a_choice_made_by_code_checks_its_radio_at_once(suite_dialog) -> None:
    unit = "state:project/model/walls/[W-12]/thickness"
    suite_dialog.choose(unit, "theirs")
    checked = [r.text() for r in _radios(suite_dialog) if r.isChecked()]
    assert checked == ["Keep theirs"]
    assert suite_dialog.choices() == {unit: "theirs"}
    suite_dialog.choose("doc:memoria#3:4", "mine")  # not the open clash
    assert [r.text() for r in _radios(suite_dialog) if r.isChecked()] == [
        "Keep theirs"
    ]


def test_spanish_labels_are_complete() -> None:
    assert set(rd._LABELS["es"]) == set(rd._LABELS["en"])
    assert set(rd._LABELS["es"]["kinds"]) == set(rd._LABELS["en"]["kinds"])


def test_a_manual_value_chosen_by_code_is_shown_in_the_open_clash(
    suite_dialog,
) -> None:
    unit = "state:project/model/walls/[W-12]/thickness"
    suite_dialog.choose(unit, "manual", "0.22")
    assert suite_dialog._manual_edit.text() == "0.22"
    assert [r.text() for r in _radios(suite_dialog) if r.isChecked()] == [
        "Write the value"
    ]
    assert suite_dialog.choices() == {unit: "manual"}


def _declared_plan(**declared) -> Plan:
    plan = _suite_plan()
    for name, value in declared.items():
        setattr(plan.clashes[0], name, value)
    return plan


def test_a_declared_field_shows_its_unit_precision_and_label() -> None:
    box = rd.ReconcileDialog(
        _declared_plan(
            field_unit="m", field_decimals=2, field_label="Wall thickness"
        ),
        language="en",
    )
    assert _texts(box)[:3] == ["0.20 m", "0.25 m", "0.15 m"]
    head = cast(Any, box._detail_layout.itemAt(0).widget()).text()
    assert head == "Element W-12 (Masonry wall W-12): Wall thickness"
    box.deleteLater()


def test_an_undeclared_field_is_shown_as_stored() -> None:
    box = rd.ReconcileDialog(_suite_plan(), language="en")
    assert _texts(box)[:3] == ["0.20", "0.25", "0.15"]
    box.deleteLater()


def test_a_declared_field_holding_text_or_a_flag_is_left_alone() -> None:
    plan = Plan(
        [
            Clash(
                "u1", "modified_both", {"a": "hello", "b": "true"},
                {"a": "1", "b": "2"}, has_base=True, base="[1]",
                path=["[W]", "thickness"], record={"id": "W", "name": None},
            )
        ],
        sides=("a", "b"),
    )
    cast(Any, plan.clashes[0]).field_unit = "m"
    cast(Any, plan.clashes[0]).field_decimals = 2
    box = rd.ReconcileDialog(plan, language="en")
    assert _texts(box)[:3] == ["hello", "true", "[1]"]
    assert box._manual_edit.placeholderText() == "m"
    box.deleteLater()


def test_a_stored_instant_without_an_offset_is_shown_as_written() -> None:
    assert rd._local_time("2026-12-17T10:03:11") == "2026-12-17 10:03"


def test_a_document_clash_names_the_section_of_its_paragraphs() -> None:
    plan = _suite_plan()
    cast(Any, plan.clashes[1]).heading = "Design loads"
    box = rd.ReconcileDialog(plan, language="en")
    assert box._list.item(1).text().startswith(
        "Document memoria, section Design loads, paragraphs 3 to 4"
    )
    box.deleteLater()
    es = rd.ReconcileDialog(plan, language="es")
    assert "sección Design loads" in es._list.item(1).text()
    es.deleteLater()


def test_a_scalar_is_one_read_only_line_and_prose_keeps_its_box(
    suite_dialog,
) -> None:
    layout = suite_dialog._detail_layout
    kinds = [type(layout.itemAt(i).widget()) for i in range(layout.count())]
    # mine, theirs, the original, and the single-line manual value
    assert kinds.count(QLineEdit) == 4
    lines = [
        layout.itemAt(i).widget()
        for i in range(layout.count())
        if isinstance(layout.itemAt(i).widget(), QLineEdit)
    ]
    assert [line.isReadOnly() for line in lines] == [True, True, True, False]
    suite_dialog._list.setCurrentRow(1)  # the document clash
    layout = suite_dialog._detail_layout
    boxes = [
        layout.itemAt(i).widget()
        for i in range(layout.count())
        if isinstance(layout.itemAt(i).widget(), QPlainTextEdit)
    ]
    assert len(boxes) >= 3 and boxes[0].isReadOnly()


def test_a_scalar_that_spans_lines_keeps_the_box() -> None:
    plan = Plan(
        [
            Clash(
                "u",
                "modified_both",
                {"a": "x\ny", "b": "z"},
                {"a": "1", "b": "2"},
            )
        ],
        sides=("a", "b"),
    )
    box = rd.ReconcileDialog(plan, language="en")
    assert isinstance(box._detail_layout.itemAt(3).widget(), QPlainTextEdit)
    box.deleteLater()


def test_the_clash_list_wraps_its_rows_and_has_no_horizontal_scrollbar(
    suite_dialog,
) -> None:
    lst = suite_dialog._list
    assert lst.wordWrap()
    assert lst.horizontalScrollBarPolicy() == (
        Qt.ScrollBarPolicy.ScrollBarAlwaysOff
    )


def test_a_document_clash_keeps_the_manual_box(suite_dialog) -> None:
    suite_dialog._list.setCurrentRow(1)  # the document clash
    unit = "doc:memoria#3:4"
    assert isinstance(suite_dialog._manual_edit, QPlainTextEdit)
    suite_dialog._manual_edit.setPlainText("first\nsecond")
    suite_dialog._manual_button.setChecked(True)
    assert suite_dialog._manual[unit] == "first\nsecond"
    suite_dialog.choose(unit, "manual", "other")
    assert suite_dialog._manual_edit.toPlainText() == "other"
