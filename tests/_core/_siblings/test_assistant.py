"""The assistant capability, reached only through this door."""

from __future__ import annotations

import sys
import types
from typing import Any

import pytest

from epy_export._core._siblings import _assistant


def _stub_agent(monkeypatch, *, panel_ok: bool, built: list[dict]) -> None:
    door: Any = types.ModuleType("epy_agent.epy_suite_connect")
    door.panel_available = lambda: panel_ok
    door.create_panel = lambda **kwargs: built.append(kwargs) or "panel"
    package: Any = types.ModuleType("epy_agent")
    package.epy_suite_connect = door
    monkeypatch.setitem(sys.modules, "epy_agent", package)
    monkeypatch.setitem(sys.modules, "epy_agent.epy_suite_connect", door)


def test_unavailable_without_the_agent_package(monkeypatch) -> None:
    monkeypatch.setattr(
        _assistant.importlib.util, "find_spec", lambda name: None
    )
    assert _assistant.available() is False


@pytest.mark.parametrize("panel_ok", [True, False])
def test_available_follows_the_agent_panel(monkeypatch, panel_ok) -> None:
    _stub_agent(monkeypatch, panel_ok=panel_ok, built=[])
    monkeypatch.setattr(
        _assistant.importlib.util, "find_spec", lambda name: object()
    )
    assert _assistant.available() is panel_ok


def test_a_missing_panel_is_named(monkeypatch) -> None:
    monkeypatch.setattr(_assistant, "available", lambda: False)
    with pytest.raises(
        _assistant.AssistantUnavailableError, match="epy_agent"
    ):
        _assistant.create_panel(
            app_id="a",
            profile="p",
            context_provider=dict,
            apply_callback=None,
            language="en",
        )


def test_the_panel_is_built_by_the_agent(monkeypatch) -> None:
    built: list[dict] = []
    _stub_agent(monkeypatch, panel_ok=True, built=built)
    monkeypatch.setattr(_assistant, "available", lambda: True)
    panel = _assistant.create_panel(
        app_id="a",
        profile="p",
        context_provider=dict,
        apply_callback=None,
        language="es",
    )
    assert panel == "panel"
    assert built[0]["app_id"] == "a"
    assert built[0]["language"] == "es"
