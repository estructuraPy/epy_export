"""The suite-wide provider preference is small, durable and key-free."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from epy_export._core import _provider_prefs as prefs


def test_the_default_is_deepseek(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    assert prefs.load() == prefs.ProviderPreference()
    assert prefs.ensure_default().provider == "deepseek"
    assert (tmp_path / "provider.json").is_file()


def test_a_saved_choice_is_read_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    prefs.save("deepseek", "deepseek-v4-pro")
    assert prefs.load() == prefs.ProviderPreference(
        "deepseek", "deepseek-v4-pro"
    )


def test_a_corrupt_file_falls_back(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    (tmp_path / "provider.json").write_text("not json", encoding="utf-8")
    assert prefs.load() == prefs.ProviderPreference()


def test_a_later_choice_survives_ensure_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    prefs.save("openai", "gpt-4o")
    assert prefs.ensure_default() == prefs.ProviderPreference(
        "openai", "gpt-4o"
    )


def _clear_suite_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    """Remove every variable that could redirect the preference file."""
    for name in (
        "EPY_SUITE_HOME",
        "APPDATA",
        "XDG_CONFIG_HOME",
    ):
        monkeypatch.delenv(name, raising=False)


def test_windows_uses_appdata_when_it_is_set(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_suite_paths(monkeypatch)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setenv("APPDATA", str(tmp_path))
    assert prefs.config_home() == tmp_path / "ePy Suite"


def test_windows_without_appdata_falls_back_to_the_roaming_profile(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_suite_paths(monkeypatch)
    monkeypatch.setattr(sys, "platform", "win32")
    assert prefs.config_home() == (
        Path.home() / "AppData" / "Roaming" / "ePy Suite"
    )


def test_other_systems_honour_xdg_config_home(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _clear_suite_paths(monkeypatch)
    monkeypatch.setattr(sys, "platform", "linux")
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path))
    assert prefs.config_home() == tmp_path / "ePy Suite"


def test_other_systems_without_xdg_use_the_home_config(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _clear_suite_paths(monkeypatch)
    monkeypatch.setattr(sys, "platform", "linux")
    assert prefs.config_home() == Path.home() / ".config" / "ePy Suite"
