"""The language switch the editor apps share.

Each application keeps its own Spanish table and its own current language
(they differ), but the mechanics around them were copied four times:
looking a string up, deciding a language switch and notifying the
observers, and translating the labelled children of a dialog. They live
here once; an app passes its table, language and observers in.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from typing import Any, Protocol

__all__ = [
    "DialogI18n",
    "is_change",
    "lookup",
    "notify_observers",
    "translate_widget",
]


class DialogI18n(Protocol):
    """The slice of an application's language module the shared dialogs use.

    The dialogs live here once and ask for these three calls; an
    application passes its own ``_i18n`` module, which satisfies the
    protocol as it is.
    """

    def tr(self, text: str) -> str:
        """Return ``text`` in the active language."""
        ...

    def translate_widget(
        self,
        root: Any,  # noqa: ANN401 - a QWidget; Qt is imported lazily
    ) -> None:
        """Translate the title and labelled children of ``root``."""
        ...

    def current_language(self) -> str:
        """Return the active language code."""
        ...


ENGLISH = "en"
"""The source language: English text is its own translation."""


def lookup(text: str, language: str, table: Mapping[str, str]) -> str:
    """Return ``text`` in ``language`` (English is the identity)."""
    if language == ENGLISH:
        return text
    return table.get(text, text)


def is_change(
    requested: str, current: str, languages: Collection[str]
) -> bool:
    """Return whether ``requested`` is a known language, not ``current``."""
    return requested in languages and requested != current


def notify_observers(observers: list[Callable[[], None]]) -> None:
    """Fire every relabel callback after a language change.

    Observers whose underlying Qt objects were destroyed (closed windows)
    are dropped on first failure instead of poisoning every later switch:
    nothing unregisters them explicitly, so the registry heals itself here.
    """
    for callback in list(observers):
        try:
            callback()
        except RuntimeError as exc:
            if "already deleted" not in str(exc):
                raise
            observers.remove(callback)


def translate_widget(
    root: Any,  # noqa: ANN401 - a QWidget; Qt is imported lazily below
    translate: Callable[[str], str],
    language: str,
) -> None:
    """Translate the window title and labelled children of a widget tree.

    Reads ``language`` at call time, so it is meant to be called at the end
    of a modal dialog's ``__init__`` (dialogs are rebuilt each time they
    open). Only strings ``translate`` knows change; user data,
    untranslated labels and rich content pass through unchanged.
    """
    if language == ENGLISH:
        return
    from PySide6.QtWidgets import (  # noqa: PLC0415
        QAbstractButton,
        QGroupBox,
        QLabel,
        QLineEdit,
        QPlainTextEdit,
    )

    title = root.windowTitle()
    if title:
        root.setWindowTitle(translate(title))
    for label in root.findChildren(QLabel):
        if text := label.text():
            label.setText(translate(text))
    for button in root.findChildren(QAbstractButton):
        if text := button.text():
            button.setText(translate(text))
    for box in root.findChildren(QGroupBox):
        if text := box.title():
            box.setTitle(translate(text))
    for field in root.findChildren(QLineEdit):
        if text := field.placeholderText():
            field.setPlaceholderText(translate(text))
    for area in root.findChildren(QPlainTextEdit):
        if text := area.placeholderText():
            area.setPlaceholderText(translate(text))
