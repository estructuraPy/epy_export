"""The language switch the editor apps share."""

from __future__ import annotations

import pytest
from PySide6.QtWidgets import (
    QApplication,
    QCheckBox,
    QDialog,
    QGroupBox,
    QLabel,
    QLineEdit,
    QPlainTextEdit,
    QVBoxLayout,
)

from epy_export._core import _translations as _i18n

TABLE = {"Hello": "Hola", "Name": "Nombre", "Group": "Grupo"}


def test_english_is_the_identity() -> None:
    assert _i18n.lookup("Hello", "en", TABLE) == "Hello"


def test_a_known_string_is_translated() -> None:
    assert _i18n.lookup("Hello", "es", TABLE) == "Hola"


def test_an_unknown_string_passes_through() -> None:
    assert _i18n.lookup("Unlisted", "es", TABLE) == "Unlisted"


def test_a_known_other_language_is_a_change() -> None:
    assert _i18n.is_change("es", "en", ("en", "es")) is True


def test_the_same_language_is_not_a_change() -> None:
    assert _i18n.is_change("en", "en", ("en", "es")) is False


def test_an_unknown_language_is_not_a_change() -> None:
    assert _i18n.is_change("fr", "en", ("en", "es")) is False


def test_every_observer_is_notified() -> None:
    calls: list[str] = []
    observers = [lambda: calls.append("a"), lambda: calls.append("b")]
    _i18n.notify_observers(observers)
    assert calls == ["a", "b"]
    assert len(observers) == 2


def test_an_observer_of_a_deleted_widget_is_dropped() -> None:
    calls: list[str] = []

    def dead() -> None:
        raise RuntimeError("Internal C++ object already deleted.")

    observers = [dead, lambda: calls.append("alive")]
    _i18n.notify_observers(observers)
    assert calls == ["alive"]
    assert dead not in observers


def test_any_other_runtime_error_is_raised() -> None:
    def broken() -> None:
        raise RuntimeError("something else")

    with pytest.raises(RuntimeError, match="something else"):
        _i18n.notify_observers([broken])


@pytest.fixture(scope="module")
def qapp():
    return QApplication.instance() or QApplication([])


def _dialog() -> QDialog:
    dialog = QDialog()
    dialog.setWindowTitle("Hello")
    layout = QVBoxLayout(dialog)
    layout.addWidget(QLabel("Name"))
    layout.addWidget(QLabel(""))
    layout.addWidget(QCheckBox("Group"))
    layout.addWidget(QCheckBox(""))
    box = QGroupBox("Group")
    layout.addWidget(box)
    layout.addWidget(QGroupBox(""))
    field = QLineEdit()
    field.setPlaceholderText("Hello")
    layout.addWidget(field)
    layout.addWidget(QLineEdit())
    area = QPlainTextEdit()
    area.setPlaceholderText("Name")
    layout.addWidget(area)
    layout.addWidget(QPlainTextEdit())
    return dialog


def _translate(text: str) -> str:
    return _i18n.lookup(text, "es", TABLE)


def test_a_dialog_is_translated_in_spanish(qapp) -> None:
    dialog = _dialog()
    _i18n.translate_widget(dialog, _translate, "es")
    assert dialog.windowTitle() == "Hola"
    assert [w.text() for w in dialog.findChildren(QLabel)] == ["Nombre", ""]
    assert [w.text() for w in dialog.findChildren(QCheckBox)] == ["Grupo", ""]
    assert [w.title() for w in dialog.findChildren(QGroupBox)] == ["Grupo", ""]
    assert [w.placeholderText() for w in dialog.findChildren(QLineEdit)] == [
        "Hola",
        "",
    ]
    assert [
        w.placeholderText() for w in dialog.findChildren(QPlainTextEdit)
    ] == ["Nombre", ""]


def test_a_dialog_is_left_alone_in_english(qapp) -> None:
    dialog = _dialog()
    _i18n.translate_widget(dialog, _translate, "en")
    assert dialog.windowTitle() == "Hello"
    assert dialog.findChildren(QLabel)[0].text() == "Name"


def test_an_untitled_dialog_keeps_an_empty_title(qapp) -> None:
    dialog = QDialog()
    _i18n.translate_widget(dialog, _translate, "es")
    assert dialog.windowTitle() == ""


# --- Translator: one application's language state over its own tables ---


def _translator(language: str = "en") -> _i18n.Translator:
    return _i18n.Translator({"es": TABLE}, ("en", "es"), language)


def test_a_translator_starts_in_its_declared_language() -> None:
    assert _translator("es").current_language() == "es"
    with pytest.raises(ValueError, match="unknown start language 'fr'"):
        _translator("fr")


def test_the_source_language_is_the_identity() -> None:
    assert _translator().tr("Hello") == "Hello"


def test_a_table_language_translates_and_fills_values() -> None:
    translator = _translator("es")
    assert translator.tr("Hello") == "Hola"
    assert translator.tr("Unknown") == "Unknown"
    assert translator.tr("{n} items", {"n": 3}) == "3 items"


def test_a_message_id_table_serves_every_language() -> None:
    translator = _i18n.Translator(
        {"en": {"greet": "Hi {who}"}, "es": {"greet": "Hola {who}"}},
        ("en", "es"),
    )
    assert translator.tr("greet", {"who": "Ana"}) == "Hi Ana"
    translator.set_language("es")
    assert translator.tr("greet", {"who": "Ana"}) == "Hola Ana"


def test_a_language_switch_notifies_once_and_ignores_no_change() -> None:
    translator = _translator()
    calls: list[str] = []
    translator.on_language_changed(lambda: calls.append("x"))
    translator.set_language("en")
    translator.set_language("fr")
    translator.set_language("es")
    assert calls == ["x"]
    assert translator.current_language() == "es"


def test_a_translator_translates_a_dialog_only_with_a_table(qapp) -> None:
    translator = _translator()
    dialog = _dialog()
    translator.translate_widget(dialog)
    assert dialog.windowTitle() == "Hello"
    translator.set_language("es")
    translator.translate_widget(dialog)
    assert dialog.windowTitle() == "Hola"
    assert dialog.findChildren(QLabel)[0].text() == "Nombre"
