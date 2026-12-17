"""The suite-wide provider preference is small, durable and key-free."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from epy_export._core import _provider_prefs as prefs


class _AgentDoor:
    """The agent door: local provider unless Studio stored a choice."""

    @staticmethod
    def preferred_provider() -> str:
        return "ollama"

    @staticmethod
    def preferred_model() -> str:
        return ""


@pytest.fixture
def agent(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    asked: list[str] = []

    def door(module: str, *, why: str) -> _AgentDoor:
        asked.append(module)
        return _AgentDoor()

    monkeypatch.setattr(prefs, "load_backend", door)
    return asked


def test_with_nothing_stored_the_default_is_the_agents_local_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agent: list[str]
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    assert prefs.load() == prefs.ProviderPreference("ollama", "")
    assert prefs.ensure_default().provider == "ollama"
    assert agent == [prefs.AGENT_DOOR, prefs.AGENT_DOOR]
    assert not (tmp_path / "provider.json").exists()  # nothing is seeded


def test_a_saved_choice_is_read_back_without_asking_the_agent(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agent: list[str]
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    prefs.save("deepseek", "deepseek-v4-pro")
    assert prefs.load() == prefs.ProviderPreference(
        "deepseek", "deepseek-v4-pro"
    )
    assert agent == []


def test_a_corrupt_file_is_refused_by_name(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agent: list[str]
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    path = tmp_path / "provider.json"
    path.write_text("not json", encoding="utf-8")
    with pytest.raises(ValueError, match="provider.json"):
        prefs.load()
    path.write_text('{"provider": "  ", "model": ""}', encoding="utf-8")
    with pytest.raises(ValueError, match="names no provider"):
        prefs.load()


def test_a_choice_needs_a_provider(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    with pytest.raises(ValueError, match="needs a provider"):
        prefs.save(" ", "m")


def test_a_stored_choice_survives_ensure_default(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, agent: list[str]
) -> None:
    monkeypatch.setenv("EPY_SUITE_HOME", str(tmp_path))
    prefs.save("openai", "gpt-4o")
    assert prefs.ensure_default() == prefs.ProviderPreference(
        "openai", "gpt-4o"
    )
    assert prefs.load().provider == "openai"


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
