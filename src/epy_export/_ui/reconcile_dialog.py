"""The shared reconcile view: every clash of a plan, one decision each.

``epy_kepygit`` finds the clashes between two or more versions of one
``.kepy`` and keeps the decisions on its ``ReconcilePlan``. This dialog is
the one place where a user makes those decisions, in every app. It carries
no reconciliation logic: it lists ``plan.clashes``, offers only the choices
the plan accepts (a side, the common ancestor, both, a manual value) and,
on acceptance, hands each choice to ``plan.resolve``. Nothing is chosen on
the user's behalf: every clash starts undecided and the dialog cannot be
accepted until each one has a choice.

Qt loads here, so whatever imports this module must have called
:func:`epy_export.pin_system_icu` first.
"""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any, Protocol

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QPlainTextEdit,
    QRadioButton,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

__all__ = ["ReconcileDialog", "ReconcileError"]

_BASE = "base"
_BOTH = "both"
_MANUAL = "manual"
_LABELS: dict[str, dict[str, Any]] = {
    "en": {
        "title": "Reconcile versions",
        "clashes": "Clashes",
        "pending": "Pending: {count}",
        "done": "Every clash has a choice.",
        "absent": "(absent)",
        "side": "Keep {label}",
        "mine": "Keep mine",
        "theirs": "Keep theirs",
        "base": "Keep the original",
        "both": "Keep both",
        "manual": "Write the value",
        "apply": "Apply",
        "cancel": "Cancel",
        "bad_manual": "The manual value is not valid JSON.",
        "decided": "decided",
        "open": "open",
        "kind": "Kind",
        "document": "Document {document}, {blocks}",
        "document_section": (
            "Document {document}, section {heading}, {blocks}"
        ),
        "paragraph": "paragraph {first}",
        "paragraphs": "paragraphs {first} to {last}",
        "element": "Element {id} ({name}): {field}",
        "element_bare": "Element {id}: {field}",
        "version": "version {version}",
        "unknown": "author not recorded",
        "side_heading": "{side}: {stamp}",
        "original": "Original",
        "label_mine": "Mine",
        "label_theirs": "Theirs",
        "kinds": {
            "modified_both": "Changed on both sides",
            "added_both": "Added on both sides",
            "deleted_vs_modified": "Deleted on one side, changed on the other",
            "renamed": "Renamed",
            "binary": "Binary value",
        },
    },
    "es": {
        "title": "Conciliar versiones",
        "clashes": "Choques",
        "pending": "Pendientes: {count}",
        "done": "Todos los choques tienen una decisión.",
        "absent": "(ausente)",
        "side": "Conservar {label}",
        "mine": "Conservar la mía",
        "theirs": "Conservar la ajena",
        "base": "Conservar la original",
        "both": "Conservar ambas",
        "manual": "Escribir el valor",
        "apply": "Aplicar",
        "cancel": "Cancelar",
        "bad_manual": "El valor manual no es JSON válido.",
        "decided": "decidido",
        "open": "abierto",
        "kind": "Tipo",
        "document": "Documento {document}, {blocks}",
        "document_section": (
            "Documento {document}, sección {heading}, {blocks}"
        ),
        "paragraph": "párrafo {first}",
        "paragraphs": "párrafos {first} a {last}",
        "element": "Elemento {id} ({name}): {field}",
        "element_bare": "Elemento {id}: {field}",
        "version": "versión {version}",
        "unknown": "autor no registrado",
        "side_heading": "{side}: {stamp}",
        "original": "Original",
        "label_mine": "Mía",
        "label_theirs": "Ajena",
        "kinds": {
            "modified_both": "Cambiado en ambos lados",
            "added_both": "Añadido en ambos lados",
            "deleted_vs_modified": (
                "Eliminado en un lado y cambiado en el otro"
            ),
            "renamed": "Renombrado",
            "binary": "Valor binario",
        },
    },
}


def _local_time(stamp: str) -> str:
    """Return a stored instant as local ``YYYY-MM-DD HH:MM``.

    An instant stored with an offset (UTC for the plans of ``epy_kepygit``)
    is shown in the machine's local zone; one stored without an offset is
    already local and is shown as written.
    """
    moment = datetime.fromisoformat(stamp)
    if moment.tzinfo is not None:
        moment = moment.astimezone()
    return moment.strftime("%Y-%m-%d %H:%M")


class ReconcileError(ValueError):
    """The dialog was asked for something the plan cannot offer."""


class ReconcilePlanView(Protocol):
    """What the dialog needs of an ``epy_kepygit`` ``ReconcilePlan``."""

    clashes: list[Any]

    def labels(self) -> list[str]:
        """Return the side labels in plan order."""
        ...

    def resolve(self, unit: str, choice: str, *, manual: Any = None) -> None:
        """Resolve one clash."""
        ...


class ReconcileDialog(QDialog):
    """List the clashes of a plan and let the user decide each one."""

    def __init__(
        self,
        plan: ReconcilePlanView,
        *,
        language: str,
        parent: QWidget | None = None,
    ) -> None:
        """Build the dialog; every clash starts undecided.

        Args:
            plan: The reconcile plan whose clashes are decided.
            language: ``"es"`` or ``"en"``.
            parent: Optional Qt parent.

        Raises:
            ReconcileError: On an unknown language.
        """
        super().__init__(parent)
        if language not in _LABELS:
            raise ReconcileError(
                f"unknown language {language!r}; languages are "
                f"{list(_LABELS)}"
            )
        self._plan = plan
        self._text = _LABELS[language]
        self._shown: str | None = None
        self._radios: dict[str, QRadioButton] = {}
        self._choices: dict[str, str] = {}
        self._manual: dict[str, str] = {}
        self.setWindowTitle(self._text["title"])

        self._list = QListWidget(self)
        self._list.setWordWrap(True)
        self._list.setTextElideMode(Qt.TextElideMode.ElideNone)
        self._list.setHorizontalScrollBarPolicy(
            Qt.ScrollBarPolicy.ScrollBarAlwaysOff
        )
        self._detail = QWidget(self)
        self._detail_layout = QVBoxLayout(self._detail)
        self._detail_layout.setAlignment(Qt.AlignmentFlag.AlignTop)
        self._status = QLabel(self)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        self._ok = self._buttons.button(QDialogButtonBox.StandardButton.Ok)
        self._ok.setText(self._text["apply"])
        self._buttons.button(
            QDialogButtonBox.StandardButton.Cancel
        ).setText(self._text["cancel"])

        split = QSplitter(self)
        left = QWidget(split)
        column = QVBoxLayout(left)
        column.addWidget(QLabel(self._text["clashes"], left))
        column.addWidget(self._list, 1)
        split.addWidget(left)
        split.addWidget(self._detail)
        layout = QVBoxLayout(self)
        layout.addWidget(split, 1)
        layout.addWidget(self._status)
        layout.addWidget(self._buttons)

        for clash in plan.clashes:
            item = QListWidgetItem(self._list)
            item.setData(Qt.ItemDataRole.UserRole, clash.unit)
        self._refresh_list()
        self._list.currentRowChanged.connect(self._show)
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        if plan.clashes:
            self._list.setCurrentRow(0)
        self._refresh_status()

    # ------------------------------------------------------------ reading

    def choices(self) -> dict[str, str]:
        """Return the choice made so far for each unit."""
        return dict(self._choices)

    def pending(self) -> list[str]:
        """Return the units that still have no choice."""
        return [
            clash.unit
            for clash in self._plan.clashes
            if clash.unit not in self._choices
        ]

    def status(self) -> str:
        """Return the progress message now shown."""
        return self._status.text()

    def can_apply(self) -> bool:
        """Return whether every clash has a choice."""
        return self._ok.isEnabled()

    def offered(self, unit: str) -> list[str]:
        """Return the choices the plan accepts for ``unit``.

        Raises:
            ReconcileError: Naming the unit, when it is no clash of the plan.
        """
        clash = self._clash(unit)
        offered = list(self._plan.labels())
        if clash.has_base:
            offered.append(_BASE)
        if len({d for d in clash.digests.values() if d is not None}) >= 2:
            offered.append(_BOTH)
        offered.append(_MANUAL)
        return offered

    # ----------------------------------------------------------- deciding

    def choose(
        self, unit: str, choice: str, manual: str | None = None
    ) -> None:
        """Record a choice for ``unit`` (what a click on its option does).

        Args:
            unit: A clash id of the plan.
            choice: One of :meth:`offered`.
            manual: The text of the value when ``choice`` is ``manual``.

        Raises:
            ReconcileError: When the unit or the choice is not offered, or a
                manual value is missing or, for a path clash, not valid JSON.
        """
        if choice not in self.offered(unit):
            raise ReconcileError(
                f"{unit}: {choice!r} is not offered; the choices are "
                f"{self.offered(unit)}"
            )
        if choice == _MANUAL:
            if manual is None or not manual.strip():
                raise ReconcileError(f"{unit}: a manual value needs a text")
            self._manual[unit] = manual
            self._manual_value(unit)
        self._choices[unit] = choice
        self._refresh_list()
        self._refresh_status()
        self._sync_radios(unit)

    def accept(self) -> None:
        """Hand every choice to the plan, then close; undecided stays open."""
        if not self.can_apply():
            return
        for unit, choice in self._choices.items():
            if choice == _MANUAL:
                self._plan.resolve(
                    unit, choice, manual=self._manual_value(unit)
                )
            else:
                self._plan.resolve(unit, choice)
        super().accept()

    # ----------------------------------------------------------- internals

    def _clash(self, unit: str) -> Any:
        for clash in self._plan.clashes:
            if clash.unit == unit:
                return clash
        raise ReconcileError(f"{unit!r} is not a clash of this plan")

    def _manual_value(self, unit: str) -> Any:
        """Return the typed value: JSON for a path clash, text otherwise."""
        text = self._manual[unit]
        if self._clash(unit).path is None:
            return text
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise ReconcileError(
                f"{unit}: {self._text['bad_manual']} ({error})"
            ) from error

    def _refresh_list(self) -> None:
        for row in range(self._list.count()):
            item = self._list.item(row)
            unit = str(item.data(Qt.ItemDataRole.UserRole))
            state = (
                self._text["decided"]
                if unit in self._choices
                else self._text["open"]
            )
            item.setText(f"{self._describe(self._clash(unit))} [{state}]")
            item.setToolTip(unit)

    def _refresh_status(self) -> None:
        left = len(self.pending())
        self._ok.setEnabled(left == 0)
        self._status.setText(
            self._text["done"]
            if left == 0
            else self._text["pending"].format(count=left)
        )

    def _show(self, row: int) -> None:
        """Show the values of the clash on ``row`` and its options."""
        while self._detail_layout.count():
            self._detail_layout.takeAt(0).widget().deleteLater()
        self._radios = {}
        if row < 0:
            self._shown = None
            return
        unit = str(self._list.item(row).data(Qt.ItemDataRole.UserRole))
        self._shown = unit
        clash = self._clash(unit)
        head = QLabel(self._describe(clash))
        head.setToolTip(f"{unit} ({clash.kind})")
        head.setWordWrap(True)
        title_font = head.font()
        title_font.setBold(True)
        title_font.setPointSizeF(title_font.pointSizeF() * 1.15)
        head.setFont(title_font)
        self._detail_layout.addWidget(head)
        self._detail_layout.addWidget(
            QLabel(self._text["kinds"].get(clash.kind, clash.kind))
        )
        absent = self._text["absent"]
        for label, value in clash.values.items():
            self._detail_layout.addWidget(
                QLabel(self._side_heading(label, clash.changed_by.get(label)))
            )
            self._detail_layout.addWidget(
                self._read_only(
                    clash,
                    absent if value is None else self._display(clash, value),
                )
            )
        if clash.has_base:
            self._detail_layout.addWidget(QLabel(self._text["original"]))
            self._detail_layout.addWidget(
                self._read_only(
                    clash,
                    absent
                    if clash.base is None
                    else self._display(clash, clash.base),
                )
            )
        for choice in self.offered(unit):
            button = self._option(unit, choice)
            self._radios[choice] = button
            self._detail_layout.addWidget(button)
        self._manual_edit = self._manual_editor(clash, unit)
        self._manual_edit.textChanged.connect(
            lambda: self._typed(unit)
        )
        self._detail_layout.addWidget(self._manual_edit)

    def _manual_editor(
        self, clash: Any, unit: str
    ) -> QLineEdit | QPlainTextEdit:
        """Return the editor of the manual value: one line for a scalar.

        A scalar field gets the single-line editor of the value fields,
        with the declared unit as its hint; only a document clash needs the
        multi-line box.
        """
        text = self._manual.get(unit, "")
        if clash.doc_path is None:
            line = QLineEdit(text)
            line.setPlaceholderText(getattr(clash, "field_unit", None) or "")
            return line
        box = QPlainTextEdit(text)
        box.setMaximumHeight(70)
        return box

    def _set_manual(self, text: str) -> None:
        """Put ``text`` in the manual editor, whichever kind it is."""
        if isinstance(self._manual_edit, QLineEdit):
            self._manual_edit.setText(text)
        else:
            self._manual_edit.setPlainText(text)

    def _manual_text(self) -> str:
        """Return the text of the manual editor, whichever kind it is."""
        if isinstance(self._manual_edit, QLineEdit):
            return self._manual_edit.text()
        return self._manual_edit.toPlainText()

    @staticmethod
    def _read_only(clash: Any, text: str) -> QLineEdit | QPlainTextEdit:
        """Return a read-only field: one line for a scalar, a box for prose.

        Only a document clash, or a value that already spans lines, needs
        the multi-line box.
        """
        if clash.doc_path is None and "\n" not in text:
            line = QLineEdit(text)
            line.setReadOnly(True)
            line.setCursorPosition(0)
            return line
        box = QPlainTextEdit(text)
        box.setReadOnly(True)
        box.setMaximumHeight(70)
        return box

    def _sync_radios(self, unit: str) -> None:
        """Show a decision made by :meth:`choose` on the open clash."""
        if unit != self._shown:
            return
        chosen = self._choices.get(unit)
        for choice, button in self._radios.items():
            blocked = button.blockSignals(True)
            button.setChecked(choice == chosen)
            button.blockSignals(blocked)
        if chosen == _MANUAL:
            blocked = self._manual_edit.blockSignals(True)
            self._set_manual(self._manual[unit])
            self._manual_edit.blockSignals(blocked)

    @staticmethod
    def _field(clash: Any) -> str:
        """Return the field of a record clash, without its record path."""
        brackets = [
            i for i, part in enumerate(clash.path) if part.startswith("[")
        ]
        tail = clash.path[brackets[-1] + 1 :] if brackets else clash.path
        return ".".join(tail) or clash.path[-1]

    def _display(self, clash: Any, value: str) -> str:
        """Return ``value`` with the unit and precision the project declares.

        The plan carries them on the clash (``field_unit`` and
        ``field_decimals``);
        a field the project does not declare is shown as stored, never with
        a guessed unit.
        """
        if clash.record is None or not clash.path:
            return value
        unit = getattr(clash, "field_unit", None)
        decimals = getattr(clash, "field_decimals", None)
        if unit is None or decimals is None:
            return value
        try:
            number = json.loads(value)
        except ValueError:
            return value
        if isinstance(number, bool) or not isinstance(number, (int, float)):
            return value
        return f"{number:.{decimals}f} {unit}"

    def _describe(self, clash: Any) -> str:
        """Return the human label of a clash; the raw id is a tooltip."""
        text = self._text
        if clash.doc_path is not None and clash.blocks:
            first, last = clash.blocks[0], clash.blocks[-1]
            blocks = (
                text["paragraph"].format(first=first)
                if first == last
                else text["paragraphs"].format(first=first, last=last)
            )
            heading = getattr(clash, "heading", None)
            if heading:
                return text["document_section"].format(
                    document=clash.doc_path, heading=heading, blocks=blocks
                )
            return text["document"].format(
                document=clash.doc_path, blocks=blocks
            )
        if clash.record is not None and clash.path:
            field = getattr(clash, "field_label", None) or self._field(clash)
            name = clash.record.get("name")
            key = "element" if name else "element_bare"
            return text[key].format(
                id=clash.record.get("id"), name=name, field=field
            )
        return str(clash.unit)

    def _side_heading(
        self, label: str, info: dict[str, str | None] | None
    ) -> str:
        """Return ``Mine: author, when, version`` for one side."""
        text = self._text
        side = text.get(f"label_{label}", label)
        if not info:
            return side
        parts = [info.get("author") or text["unknown"]]
        if info.get("at"):
            parts.append(_local_time(str(info["at"])))
        if info.get("version"):
            parts.append(text["version"].format(version=info["version"]))
        stamp = ", ".join(parts)
        return text["side_heading"].format(side=side, stamp=stamp)

    def _option(self, unit: str, choice: str) -> QRadioButton:
        if choice in (_BASE, _BOTH, _MANUAL) or choice in ("mine", "theirs"):
            text = self._text[choice]
        else:
            text = self._text["side"].format(label=choice)
        button = QRadioButton(text)
        if choice == _MANUAL:
            self._manual_button = button
        button.setChecked(self._choices.get(unit) == choice)
        button.toggled.connect(
            lambda on, u=unit, c=choice: self._picked(u, c, on)
        )
        return button

    def _picked(self, unit: str, choice: str, on: bool) -> None:
        if not on:
            return
        if choice == _MANUAL:
            self._typed(unit)
            return
        self._try_choose(unit, choice, None)

    def _try_choose(
        self, unit: str, choice: str, manual: str | None
    ) -> None:
        """Record a click; a refused one is shown, never swallowed."""
        try:
            self.choose(unit, choice, manual)
        except ReconcileError as error:
            self._choices.pop(unit, None)
            self._refresh_list()
            self._ok.setEnabled(False)
            self._status.setText(str(error))

    def _typed(self, unit: str) -> None:
        """Follow the manual text; it counts while its option is chosen."""
        text = self._manual_text()
        self._manual[unit] = text
        if not self._manual_button.isChecked():
            return
        if text.strip():
            self._try_choose(unit, _MANUAL, text)
            return
        self._choices.pop(unit, None)
        self._refresh_list()
        self._refresh_status()
