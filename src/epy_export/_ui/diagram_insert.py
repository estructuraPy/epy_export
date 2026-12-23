"""One shared "insert diagram" dialog for every document app.

A kind picker fed by the owner's list (es/en names), a small source editor
and a live preview that shows exactly the owner's static HTML. The dialog
carries no vocabulary and no renderer: the kinds, the sample sources, the
validation and the HTML all come from the :class:`DiagramOwner` it is
given (see :func:`epy_export.epy_suite_connect.diagram_owner`).

An app adopts it with three lines: build the dialog, ``exec()`` it, and
insert :meth:`DiagramInsertDialog.markdown` at the editor caret when it
returns ``Accepted``.

Qt loads here, so whatever imports this module must have called
:func:`epy_export.pin_system_icu` first.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Protocol, cast

from PySide6.QtCore import QSignalBlocker, Signal
from PySide6.QtWidgets import (
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QLabel,
    QPlainTextEdit,
    QSplitter,
    QVBoxLayout,
    QWidget,
)

from epy_export._core._markdown_writers._diagrams import (
    DiagramError,
    DiagramOwner,
    fence,
)

__all__ = ["DiagramInsertDialog", "HtmlView"]

_LABELS = {
    "en": {
        "title": "Insert diagram",
        "kind": "Diagram type",
        "source": "Source",
        "insert": "Insert",
        "cancel": "Cancel",
        "ok": "The diagram is valid.",
    },
    "es": {
        "title": "Insertar diagrama",
        "kind": "Tipo de diagrama",
        "source": "Fuente",
        "insert": "Insertar",
        "cancel": "Cancelar",
        "ok": "El diagrama es válido.",
    },
}


class HtmlView(Protocol):
    """A widget that can show an HTML string."""

    def setHtml(self, html: str) -> None:  # noqa: N802 - Qt's name
        """Show ``html``."""
        ...


def _web_view() -> QWidget:
    """Create the default preview: the Qt web engine view."""
    from PySide6.QtWebEngineWidgets import QWebEngineView  # noqa: PLC0415

    return QWebEngineView()


class DiagramInsertDialog(QDialog):
    """Pick a kind, edit its source, see it, and take the fenced block.

    Signals:
        inserted: Emitted with the fenced Markdown block on acceptance.
    """

    inserted = Signal(str)

    def __init__(
        self,
        owner: DiagramOwner,
        *,
        language: str,
        identity_id: str,
        kind: str | None = None,
        view_factory: Callable[[], QWidget] = _web_view,
        parent: QWidget | None = None,
    ) -> None:
        """Build the dialog.

        Args:
            owner: The owner of the diagram vocabulary.
            language: ``"es"`` or ``"en"``.
            identity_id: The identity the preview is themed with.
            kind: The kind to start on; the owner's first kind if omitted.
            view_factory: Builds the preview widget, which must have
                ``setHtml``; the Qt web engine view by default.
            parent: Optional Qt parent.

        Raises:
            DiagramError: On an unknown language or kind, or an owner that
                offers no kind.
        """
        super().__init__(parent)
        if language not in _LABELS:
            raise DiagramError(
                f"unknown language {language!r}; languages are {list(_LABELS)}"
            )
        kinds = owner.diagram_kinds()
        if not kinds:
            raise DiagramError("the owner offers no diagram kind")
        if kind is not None and kind not in kinds:
            raise DiagramError(
                f"unknown diagram kind {kind!r}; the owner offers "
                f"{list(kinds)}"
            )
        self._owner = owner
        self._language = language
        self._identity_id = identity_id
        self._labels = _LABELS[language]
        self._sample = ""
        self.setWindowTitle(self._labels["title"])

        self._kinds = QComboBox(self)
        for item in kinds:
            self._kinds.addItem(owner.diagram_kind_name(item, language), item)
        self._editor = QPlainTextEdit(self)
        preview = view_factory()
        self._view = cast("HtmlView", preview)
        self._status = QLabel(self)
        self._buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        self._ok = self._buttons.button(QDialogButtonBox.StandardButton.Ok)
        self._ok.setText(self._labels["insert"])
        cancel = self._buttons.button(QDialogButtonBox.StandardButton.Cancel)
        cancel.setText(self._labels["cancel"])

        split = QSplitter(self)
        left = QWidget(split)
        column = QVBoxLayout(left)
        column.addWidget(QLabel(self._labels["kind"], left))
        column.addWidget(self._kinds)
        column.addWidget(QLabel(self._labels["source"], left))
        column.addWidget(self._editor, 1)
        split.addWidget(left)
        split.addWidget(preview)
        layout = QVBoxLayout(self)
        layout.addWidget(split, 1)
        layout.addWidget(self._status)
        layout.addWidget(self._buttons)

        self._kinds.currentIndexChanged.connect(self._kind_changed)
        self._editor.textChanged.connect(self._refresh)
        self._buttons.accepted.connect(self.accept)
        self._buttons.rejected.connect(self.reject)
        if kind is not None:
            self._kinds.setCurrentIndex(kinds.index(kind))
        self._kind_changed()

    def kind(self) -> str:
        """Return the selected kind id."""
        return str(self._kinds.currentData())

    def source(self) -> str:
        """Return the source in the editor."""
        return self._editor.toPlainText()

    def set_source(self, text: str) -> None:
        """Replace the source in the editor."""
        self._editor.setPlainText(text)

    def status(self) -> str:
        """Return the validation message now shown."""
        return self._status.text()

    def can_insert(self) -> bool:
        """Return whether the current source may be inserted."""
        return self._ok.isEnabled()

    def markdown(self) -> str:
        """Return the fenced block for the current kind and source.

        Raises:
            DiagramError: When the source is not valid for the kind.
        """
        return fence(self._owner, self.kind(), self.source())

    def accept(self) -> None:
        """Emit the block, then close; a bad source keeps the dialog open."""
        if not self.can_insert():
            return
        self.inserted.emit(self.markdown())
        super().accept()

    def _kind_changed(self) -> None:
        """Start the new kind from its sample unless the user typed."""
        current = self.source()
        sample = self._owner.diagram_sample(self.kind(), self._language)
        if not current.strip() or current == self._sample:
            self._sample = sample
            self._editor.setPlainText(sample)
        self._refresh()

    def _follow_source(self) -> None:
        """Select the kind the typed source belongs to, as the owner decides.

        A source the owner cannot place (empty, unknown or ambiguous) keeps
        the kind the user chose: the validation below says what is wrong.
        """
        source = self.source()
        if not source.strip() or source == self._sample:
            return
        try:
            kind = self._owner.diagram_kind_of(source)
        except ValueError:
            return
        index = self._kinds.findData(kind)
        if index == self._kinds.currentIndex():
            return
        with QSignalBlocker(self._kinds):
            self._kinds.setCurrentIndex(index)
        self._sample = ""

    def _refresh(self) -> None:
        """Validate the source and redraw the preview when it is valid."""
        self._follow_source()
        try:
            self._owner.diagram_validate(self.kind(), self.source())
        except ValueError as error:
            self._ok.setEnabled(False)
            self._status.setText(str(error))
            return
        html = self._owner.diagram_html(
            self.kind(), self.source(), self._identity_id, self._language
        )
        self._view.setHtml(html)
        self._ok.setEnabled(True)
        self._status.setText(self._labels["ok"])
