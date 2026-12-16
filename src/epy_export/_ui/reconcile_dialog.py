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
from typing import Any, Protocol

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (
    QDialog,
    QDialogButtonBox,
    QLabel,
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
_LABELS = {
    "en": {
        "title": "Reconcile versions",
        "clashes": "Clashes",
        "pending": "Pending: {count}",
        "done": "Every clash has a choice.",
        "absent": "(absent)",
        "side": "Keep the version of {label}",
        "base": "Keep the common ancestor",
        "both": "Keep both",
        "manual": "Write the value",
        "apply": "Apply",
        "cancel": "Cancel",
        "bad_manual": "The manual value is not valid JSON.",
        "decided": "decided",
        "open": "open",
        "kind": "Kind",
    },
    "es": {
        "title": "Conciliar versiones",
        "clashes": "Choques",
        "pending": "Pendientes: {count}",
        "done": "Todos los choques tienen una decisión.",
        "absent": "(ausente)",
        "side": "Conservar la versión de {label}",
        "base": "Conservar el ancestro común",
        "both": "Conservar ambas",
        "manual": "Escribir el valor",
        "apply": "Aplicar",
        "cancel": "Cancelar",
        "bad_manual": "El valor manual no es JSON válido.",
        "decided": "decidido",
        "open": "abierto",
        "kind": "Tipo",
    },
}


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
        self._choices: dict[str, str] = {}
        self._manual: dict[str, str] = {}
        self.setWindowTitle(self._text["title"])

        self._list = QListWidget(self)
        self._detail = QWidget(self)
        self._detail_layout = QVBoxLayout(self._detail)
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
            item.setText(f"{unit} [{state}]")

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
        if row < 0:
            return
        unit = str(self._list.item(row).data(Qt.ItemDataRole.UserRole))
        clash = self._clash(unit)
        self._detail_layout.addWidget(
            QLabel(f"{unit} - {self._text['kind']}: {clash.kind}")
        )
        absent = self._text["absent"]
        for label, value in clash.values.items():
            self._detail_layout.addWidget(QLabel(label))
            view = QPlainTextEdit(absent if value is None else value)
            view.setReadOnly(True)
            view.setMaximumHeight(70)
            self._detail_layout.addWidget(view)
        if clash.has_base:
            self._detail_layout.addWidget(QLabel(_BASE))
            ancestor = QPlainTextEdit(
                absent if clash.base is None else clash.base
            )
            ancestor.setReadOnly(True)
            ancestor.setMaximumHeight(70)
            self._detail_layout.addWidget(ancestor)
        for choice in self.offered(unit):
            self._detail_layout.addWidget(self._option(unit, choice))
        self._manual_edit = QPlainTextEdit(self._manual.get(unit, ""))
        self._manual_edit.setMaximumHeight(70)
        self._manual_edit.textChanged.connect(
            lambda: self._typed(unit)
        )
        self._detail_layout.addWidget(self._manual_edit)

    def _option(self, unit: str, choice: str) -> QRadioButton:
        if choice in (_BASE, _BOTH, _MANUAL):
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
        text = self._manual_edit.toPlainText()
        self._manual[unit] = text
        if not self._manual_button.isChecked():
            return
        if text.strip():
            self._try_choose(unit, _MANUAL, text)
            return
        self._choices.pop(unit, None)
        self._refresh_list()
        self._refresh_status()
