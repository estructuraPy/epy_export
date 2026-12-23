"""The language switch the editor apps share.

Each application keeps its own tables (its texts), but the mechanics
around them were copied in every editor app: looking a string up, deciding
a language switch and notifying the observers, and translating the
labelled children of a dialog. They live here once, in :class:`Translator`:
an application builds one from its own tables and binds its ``tr``,
``set_language``, ``current_language``, ``on_language_changed`` and
``translate_widget`` to it.
"""

from __future__ import annotations

from collections.abc import Callable, Collection, Mapping
from typing import Any, Protocol

__all__ = [
    "DialogI18n",
    "Translator",
    "is_change",
    "lookup",
    "notify_observers",
    "translate_widget",
]


class DialogI18n(Protocol):
    """The slice of an application's language module the shared dialogs use.

    The dialogs live here once and ask for these three calls; an
    application passes its own ``_translations`` module, which satisfies the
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
    _translate_tree(root, translate)


def _translate_tree(
    root: Any,  # noqa: ANN401 - a QWidget; Qt is imported lazily below
    translate: Callable[[str], str],
) -> None:
    """Pass the title and labelled children of ``root`` to ``translate``."""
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


class Translator:
    """One application's language state over its own tables.

    ``tables`` maps a language code to that language's texts, keyed by the
    source string (or by a message id). A language without a table is the
    source language: its text is the key itself. ``languages`` names the
    codes the application offers; ``language`` is the one it starts in.
    """

    def __init__(
        self,
        tables: Mapping[str, Mapping[str, str]],
        languages: Collection[str],
        language: str = ENGLISH,
    ) -> None:
        if language not in languages:
            raise ValueError(
                f"unknown start language {language!r}; "
                f"the languages are {sorted(languages)}"
            )
        self.tables = tables
        self.languages = languages
        self.language = language
        self.observers: list[Callable[[], None]] = []

    def tr(self, text: str, values: Mapping[str, object] | None = None) -> str:
        """Return ``text`` in the active language, filled with ``values``."""
        label = self.tables.get(self.language, {}).get(text, text)
        return label.format_map(values) if values else label

    def set_language(self, language: str) -> None:
        """Switch the active language and relabel every registered widget."""
        if not is_change(language, self.language, self.languages):
            return
        self.language = language
        notify_observers(self.observers)

    def current_language(self) -> str:
        """Return the active language code."""
        return self.language

    def on_language_changed(self, callback: Callable[[], None]) -> None:
        """Register a relabel callback fired on every language change."""
        self.observers.append(callback)

    def translate_widget(
        self,
        root: Any,  # noqa: ANN401 - a QWidget; Qt is imported lazily
    ) -> None:
        """Translate the title and labelled children of ``root``.

        Meant for the end of a modal dialog's ``__init__``: the language is
        read at call time. Only texts the active table holds change.
        """
        if self.language in self.tables:
            _translate_tree(root, self.tr)
