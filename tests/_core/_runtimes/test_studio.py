"""The installer words every application prints, built from its manifest."""

from __future__ import annotations

from dataclasses import dataclass

from epy_export._core._runtimes import _studio


@dataclass(frozen=True)
class Entry:
    app_id: str = "epy_demo"
    document_types: tuple[str, ...] = ("md", "qmd")
    entry_point: str = "epy_demo.app"
    claims_default: bool = True
    registers: bool = True


NOTHING = Entry(document_types=(), claims_default=False, registers=False)
OPEN_WITH = Entry(claims_default=False)


def test_registration_names_each_type() -> None:
    assert _studio.registration_lines(Entry(), ["--as-default"]) == [
        "epy_demo: registers md,qmd as default.",
        "  .md -> epy_demo",
        "  .qmd -> epy_demo",
    ]


def test_registration_defaults_to_open_with() -> None:
    lines = _studio.registration_lines(Entry())
    assert lines[0] == "epy_demo: registers md,qmd as openwith."


def test_an_application_that_cannot_be_default_registers_open_with() -> None:
    lines = _studio.registration_lines(OPEN_WITH, ["--as-default"])
    assert lines[0].endswith("as openwith.")


def test_an_application_that_claims_nothing_says_so() -> None:
    assert _studio.registration_lines(NOTHING, None) == [
        "epy_demo: claims no document type; nothing to register."
    ]


def test_unregistration_names_the_removed_types() -> None:
    assert _studio.unregistration_lines(Entry()) == [
        "epy_demo: registration removed for md,qmd."
    ]


def test_unregistration_of_nothing_says_so() -> None:
    assert _studio.unregistration_lines(NOTHING) == [
        "epy_demo: claims no document type; nothing was registered to remove."
    ]


def test_the_launch_hint_names_the_application_and_its_entry() -> None:
    assert _studio.launch_hint(Entry()) == {
        "app_id": "epy_demo",
        "entry_point": "epy_demo.app",
    }
