"""The shared update action: URL shape and the no-browser fallback."""

from __future__ import annotations

import pytest

from epy_export._core._runtimes import pin_system_icu

pin_system_icu()

from epy_export._ui import _updates  # noqa: E402


def test_the_release_url_names_the_package_and_strips_noise() -> None:
    assert _updates.releases_url("  epy_quoting/ ") == (
        "https://github.com/estructuraPy/epy_quoting/releases/latest"
    )


def _patch_browser(
    monkeypatch: pytest.MonkeyPatch, accepted: bool
) -> list[str]:
    """Replace the browser call and return the URLs it was given."""
    from PySide6.QtGui import QDesktopServices

    seen: list[str] = []

    def _open(url: object) -> bool:
        seen.append(url.toString())  # type: ignore[attr-defined]
        return accepted

    monkeypatch.setattr(QDesktopServices, "openUrl", _open)
    return seen


def _patch_messages(
    monkeypatch: pytest.MonkeyPatch,
) -> list[tuple[object, ...]]:
    """Replace the informational message and return what it was told."""
    from PySide6.QtWidgets import QMessageBox

    calls: list[tuple[object, ...]] = []

    def _information(*args: object, **_kwargs: object) -> None:
        calls.append(args)

    monkeypatch.setattr(QMessageBox, "information", _information)
    return calls


def test_an_accepted_url_opens_and_says_nothing(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    seen = _patch_browser(monkeypatch, accepted=True)
    messages = _patch_messages(monkeypatch)
    assert _updates.open_releases("epy_export") is True
    assert seen == [
        "https://github.com/estructuraPy/epy_export/releases/latest"
    ]
    assert messages == []


def test_a_refused_url_without_a_parent_just_reports_failure(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_browser(monkeypatch, accepted=False)
    messages = _patch_messages(monkeypatch)
    assert _updates.open_releases("epy_export") is False
    assert messages == []


def test_a_refused_url_offers_the_address_when_there_is_a_parent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_browser(monkeypatch, accepted=False)
    messages = _patch_messages(monkeypatch)
    parent = object()
    assert _updates.open_releases("epy_export", parent) is False
    assert len(messages) == 1
    assert messages[0][0] is parent
    assert messages[0][1] == "Updates"
    assert "releases/latest" in str(messages[0][2])
