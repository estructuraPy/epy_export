"""The shared header keeps its labels translatable and its doors working."""

from __future__ import annotations

from pathlib import Path

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from epy_export._ui.app_header import (  # noqa: E402
    AppHeader,
    _labels,
    install_header,
    studio_launcher,
)


@pytest.fixture(scope="module")
def qt_app(qt_session_app):
    """One offscreen QApplication for this file."""
    return qt_session_app


def test_spanish_labels_are_complete() -> None:
    labels = _labels("es")
    assert labels["guide"] == "Guía"
    assert labels["assistant"] == "Asistente"
    assert "guía" in labels["guide_tip"]
    assert "asistente" in labels["assistant_tip"]


def test_unknown_language_falls_back_to_english() -> None:
    assert _labels("xx") == _labels("en")


def test_every_door_is_built_and_the_guide_syncs(
    qt_app: object,
) -> None:
    """The studio button reports, and the dock buttons track visibility."""
    from PySide6.QtWidgets import QDockWidget, QWidget

    host = QWidget()
    guide = QDockWidget("Guide", host)
    assistant = QDockWidget("Assistant", host)
    clicked: list[bool] = []
    header = AppHeader(
        title="epy_export",
        subtitle="Exports",
        guide_dock=guide,
        assistant_dock=assistant,
        on_studio=lambda: clicked.append(True),
        language="es",
    )
    try:
        assert header.title.text() == "epy_export"
        assert header.subtitle.text() == "Exports"
        assert header.logo.text() == "E"
        assert header.logo.accessibleName() == "epy_export"
        assert header._studio_button is not None
        assert (
            header._studio_button.toolTip()
            == "Abrir el selector de ePy Studio."
        )
        header._studio_button.click()
        assert clicked == [True]

        assert header._guide_button is not None
        assert header._guide_button.isChecked()
        guide.setVisible(False)
        assert not header._guide_button.isChecked()
        header._guide_button.click()
        assert not guide.isHidden()

        assert header._assistant_button is not None
        assert not header._assistant_button.isChecked()
        header._assistant_button.click()
        assert not assistant.isHidden()
    finally:
        header.deleteLater()
        guide.deleteLater()
        assistant.deleteLater()
        host.deleteLater()


def test_set_texts_and_language_retranslate_the_doors(
    qt_app: object,
) -> None:
    from PySide6.QtWidgets import QDockWidget

    guide = QDockWidget("Guide")
    assistant = QDockWidget("Assistant")
    header = AppHeader(
        title="Old",
        subtitle="Before",
        guide_dock=guide,
        assistant_dock=assistant,
        on_studio=lambda: None,
        language="en",
    )
    try:
        header.set_texts("New", "After")
        assert header.title.text() == "New"
        assert header.title.accessibleName() == "New"
        assert header.logo.accessibleName() == "New"
        assert header.subtitle.text() == "After"

        header.set_language("es")
        assert header._studio_button is not None
        assert header._guide_button is not None
        assert header._assistant_button is not None
        assert header._guide_button.text() == "Guía"
        assert header._assistant_button.text() == "Asistente"
        assert "selector" in header._studio_button.toolTip()
    finally:
        header.deleteLater()
        guide.deleteLater()
        assistant.deleteLater()


def test_a_header_without_doors_retranslates_silently(
    qt_app: object,
) -> None:
    header = AppHeader(title="Bare")
    try:
        header.set_language("es")
        assert header._studio_button is None
        assert header._guide_button is None
        assert header._assistant_button is None
    finally:
        header.deleteLater()


def test_a_real_logo_is_painted(qt_app: object, tmp_path: Path) -> None:
    from PySide6.QtGui import QColor, QPixmap

    logo = tmp_path / "logo.png"
    pixmap = QPixmap(8, 8)
    pixmap.fill(QColor("#0b6f88"))
    assert pixmap.save(str(logo))
    header = AppHeader(title="ePy", logo_path=logo)
    try:
        assert not header.logo.pixmap().isNull()
        assert header.logo.text() == ""
    finally:
        header.deleteLater()


def test_an_unreadable_logo_falls_back_to_the_initial(
    qt_app: object, tmp_path: Path
) -> None:
    logo = tmp_path / "logo.png"
    logo.write_bytes(b"not an image")
    header = AppHeader(title="ekg", logo_path=logo)
    try:
        assert header.logo.text() == "E"
        assert header.logo.pixmap().isNull()
    finally:
        header.deleteLater()


def test_install_header_refuses_a_non_widget() -> None:
    assert install_header(object(), title="x") is None  # type: ignore[arg-type]


def test_install_header_takes_the_central_place_when_empty(
    qt_app: object, tmp_path: Path
) -> None:
    from PySide6.QtGui import QColor, QPixmap
    from PySide6.QtWidgets import QMainWindow

    logo = tmp_path / "logo.png"
    pixmap = QPixmap(8, 8)
    pixmap.fill(QColor("#0b6f88"))
    assert pixmap.save(str(logo))
    window = QMainWindow()
    try:
        header = install_header(
            window, title="ePy", subtitle="Exports", logo_path=logo
        )
        assert isinstance(header, AppHeader)
        assert window.centralWidget() is header
        assert not window.windowIcon().isNull()
    finally:
        window.deleteLater()


def test_install_header_stacks_above_an_existing_widget(
    qt_app: object, tmp_path: Path
) -> None:
    from PySide6.QtWidgets import QLabel, QMainWindow

    window = QMainWindow()
    existing = QLabel("body")
    window.setCentralWidget(existing)
    try:
        header = install_header(
            window,
            title="ePy",
            logo_path=tmp_path / "absent.png",
        )
        container = window.centralWidget()
        assert isinstance(header, AppHeader)
        assert container is not None
        assert container is not header
        layout = container.layout()
        assert layout is not None
        assert layout.count() == 2
        first, second = layout.itemAt(0), layout.itemAt(1)
        assert first is not None and second is not None
        assert first.widget() is header
        assert second.widget() is existing
        assert window.windowIcon().isNull()
    finally:
        window.deleteLater()


def test_studio_launcher_opens_studio(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QWidget

    from epy_export._ui import app_header

    opened: list[str] = []
    monkeypatch.setattr(app_header, "open_app", opened.append)
    window = QWidget()
    try:
        studio_launcher(window)()
    finally:
        window.deleteLater()
    assert opened == ["epy_studio"]


def test_studio_launcher_warns_with_the_failure(
    qt_app: object, monkeypatch: pytest.MonkeyPatch
) -> None:
    from PySide6.QtWidgets import QMessageBox, QWidget

    from epy_export._ui import app_header

    def refuse(app_id: str) -> None:
        raise app_header.HandoffError(f"{app_id} is not installed")

    shown: list[tuple[str, str]] = []
    monkeypatch.setattr(app_header, "open_app", refuse)
    monkeypatch.setattr(
        QMessageBox,
        "warning",
        lambda parent, title, text: shown.append((title, text)),
    )
    window = QWidget()
    try:
        studio_launcher(window)()
    finally:
        window.deleteLater()
    assert shown == [("ePy Studio", "epy_studio is not installed")]
