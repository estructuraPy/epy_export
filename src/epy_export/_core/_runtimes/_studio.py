"""What every ePy application says to the Studio installer, stated once.

Each application keeps its own manifest (its identity is its own); the
words it prints for ``--register``, ``--unregister`` and the launch hint
were copied four times. They are built here from any object that carries
the manifest's fields, so the contract is testable without a display and
without touching a registry.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any, Protocol

__all__ = [
    "StudioEntry",
    "launch_hint",
    "registration_lines",
    "unregistration_lines",
]


class StudioEntry(Protocol):
    """The slice of an application manifest the installer words need."""

    @property
    def app_id(self) -> str:
        """Executable stem, and the package it is built from."""
        ...

    @property
    def document_types(self) -> tuple[str, ...]:
        """The extensions the application would handle."""
        ...

    @property
    def entry_point(self) -> str:
        """The module Studio runs to open the window."""
        ...

    @property
    def claims_default(self) -> bool:
        """Whether the application may register as the default handler."""
        ...

    @property
    def registers(self) -> bool:
        """Whether the application registers any document type."""
        ...


def registration_lines(
    entry: StudioEntry, argv: Sequence[str] | None = None
) -> list[str]:
    """Return the lines for registering ``entry``'s document types.

    Args:
        entry: The application's manifest.
        argv: The installer's arguments, inspected for ``--as-default``.

    Returns:
        One line per thing done, for the installer to print. An
        application that claims nothing returns a single line saying so,
        so "register ran and did nothing" never looks like "register
        never ran".
    """
    context = list(argv or [])
    if not entry.registers:
        return [
            f"{entry.app_id}: claims no document type; nothing to register."
        ]
    as_default = "--as-default" in context
    mode = "default" if as_default and entry.claims_default else "openwith"
    lines = [
        f"{entry.app_id}: registers {','.join(entry.document_types)} as "
        f"{mode}."
    ]
    lines.extend(f"  .{ext} -> {entry.app_id}" for ext in entry.document_types)
    return lines


def unregistration_lines(entry: StudioEntry) -> list[str]:
    """Return the lines for removing ``entry``'s registration.

    An application that claims nothing returns a single line saying so, so
    a caller can tell an absent registration from a failed one.
    """
    if not entry.registers:
        return [
            f"{entry.app_id}: claims no document type; nothing was "
            f"registered to remove."
        ]
    return [
        f"{entry.app_id}: registration removed for "
        f"{','.join(entry.document_types)}."
    ]


def launch_hint(entry: StudioEntry) -> dict[str, Any]:
    """Return the JSON-ready launch hint Studio passes for ``entry``.

    An application that needs no environment hint names itself and its
    entry point; the launcher starts it exactly as any other.
    """
    return {"app_id": entry.app_id, "entry_point": entry.entry_point}
