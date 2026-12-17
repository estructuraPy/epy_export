"""The suite's durable AI-provider preference.

Studio owns the choice, and every application reads the same small JSON
file. No key is stored here: credentials remain in the provider's
environment variable or the operating-system vault.
"""

from __future__ import annotations

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

from .._backends import load_backend
from .._files import write_text_atomic

__all__ = [
    "ProviderPreference",
    "config_home",
    "ensure_default",
    "load",
    "save",
]

AGENT_DOOR = "epy_agent.epy_suite_connect"
"""The door that owns the default provider: local first, never hosted."""


@dataclass(frozen=True)
class ProviderPreference:
    """The provider and model every assistant should start with."""

    provider: str
    model: str


def config_home() -> Path:
    """Return the writable directory holding the suite preference."""
    override = os.environ.get("EPY_SUITE_HOME")
    if override:
        return Path(override)
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        base = (
            Path(appdata) if appdata else Path.home() / "AppData" / "Roaming"
        )
        return base / "ePy Suite"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    base = Path(xdg) if xdg else Path.home() / ".config"
    return base / "ePy Suite"


def _path() -> Path:
    return config_home() / "provider.json"


def _agent_default() -> ProviderPreference:
    """Return the default the agent door declares (the local provider)."""
    door = load_backend(AGENT_DOOR, why="read the default AI provider")
    return ProviderPreference(
        door.preferred_provider(), door.preferred_model()
    )


def load() -> ProviderPreference:
    """Return the stored choice, or the agent's default when none is stored.

    Raises:
        ValueError: The stored file is not a provider choice.
    """
    path = _path()
    if not path.is_file():
        return _agent_default()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        provider = str(data["provider"]).strip()
        model = str(data["model"]).strip()
    except (OSError, ValueError, KeyError, TypeError) as exc:
        raise ValueError(f"{path} is not a provider choice: {exc}") from exc
    if not provider:
        raise ValueError(f"{path} names no provider.")
    return ProviderPreference(provider, model)


def save(provider: str, model: str) -> ProviderPreference:
    """Persist one provider/model choice for the whole suite.

    Raises:
        ValueError: ``provider`` is empty; a choice names its provider.
    """
    if not provider.strip():
        raise ValueError("A provider choice needs a provider.")
    pref = ProviderPreference(provider.strip(), model.strip())
    path = _path()
    path.parent.mkdir(parents=True, exist_ok=True)
    write_text_atomic(
        path,
        json.dumps(
            {"provider": pref.provider, "model": pref.model},
            ensure_ascii=False,
            indent=2,
        )
        + "\n",
        encoding="utf-8",
    )
    return pref


def ensure_default() -> ProviderPreference:
    """Return the effective choice; a stored one is never overwritten.

    Nothing is written when none is stored: the default belongs to the agent
    door and is read each time, so it can never go stale in a seeded file.
    """
    return load()
