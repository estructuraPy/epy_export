"""The facade's public surface, as a sibling library may import it.

The suite forbids one library reaching another through a private path, so
the pieces epy_reports, epy_slides and epy_papers need are published here
by name: the backend module, the ePy Docs adapter module, and -- through a
PEP 562 ``__getattr__`` -- the shared dialog module and its two Qt-backed
classes. The two Qt names CANNOT be a top-level import: PySide6 only loads
after ``pin_system_icu()`` has run and epy_export merely DEFINES it, so an
eager import here would load Qt before any consumer could pin and break
the pin for the whole suite.

That laziness is easy to destroy by "simplifying" the ``__getattr__``,
which is why each branch is measured rather than trusted.

The package's version is one number, in two files that must agree.

``pyproject.toml`` carries a static version and ``__init__`` carries
``__version__``. The four applications install this package FROM A GIT
TAG and then declare a floor on it, so the number pip reads is the one
in pyproject -- and the number a human bumps is usually the other.

Measured: a release bumped ``__version__`` alone. The tag installed a
distribution still calling itself 0.2.0, the floor said 0.3.0, and pip
went looking on an index this package is published on nowhere. Four
pipelines went red on "No matching distribution found", which names
neither file.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import epy_export
from epy_export._core._runtime import pin_system_icu

# Before any PySide6 import in this process, exactly as the consumers do.
pin_system_icu()


def test_the_engine_backends_module_is_public() -> None:
    from epy_export import backends
    from epy_export._core import _backends

    assert backends is _backends


def test_the_docs_engine_adapter_module_is_public() -> None:
    from epy_export import docs_adapter
    from epy_export.epy_suite_connect._adapters import _docs

    assert docs_adapter is _docs


def test_the_dialog_module_is_public() -> None:
    import epy_export
    from epy_export._ui import docs_export_dialog

    assert epy_export.docs_export_dialog is docs_export_dialog


def test_the_qt_names_resolve_to_the_dialog_classes() -> None:
    import epy_export
    from epy_export._ui import docs_export_dialog

    assert epy_export.DocsExportDialog is docs_export_dialog.DocsExportDialog
    assert epy_export.RenderWorker is docs_export_dialog.RenderWorker


def test_the_qt_widgets_and_theme_helpers_resolve_to_their_modules() -> None:
    import epy_export
    from epy_export._ui import app_header, theme_manager, workflow_guide

    assert epy_export.AppHeader is app_header.AppHeader
    assert epy_export.install_header is app_header.install_header
    assert epy_export.ThemeController is theme_manager.ThemeController
    assert epy_export.initial_theme is theme_manager.initial_theme
    assert epy_export.WorkflowGuide is workflow_guide.WorkflowGuide


def test_the_workspace_and_provider_preference_names_are_public() -> None:
    import epy_export
    from epy_export._core import _provider_prefs, _workspace
    from epy_export._ui import _theme

    assert epy_export.provider_prefs is _provider_prefs
    for name in (
        "WorkspaceError",
        "allocate_folder",
        "root_for",
        "set_root",
        "write_markdown",
    ):
        assert getattr(epy_export, name) is getattr(_workspace, name)
    assert epy_export.use_namespace is _theme.use_namespace
    assert epy_export.document_layout is _theme.document_layout


def test_the_print_lifecycle_helpers_are_public() -> None:
    import epy_export
    from epy_export._core import _qt_print

    assert epy_export.application is _qt_print.application
    assert epy_export.release_view is _qt_print.release_view


def test_an_unknown_attribute_still_raises() -> None:
    import epy_export

    with pytest.raises(AttributeError):
        _ = epy_export.not_a_public_name


ROOT = Path(__file__).resolve().parents[1]


def _declared() -> str:
    """Return the version pyproject.toml declares."""
    text = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    match = re.search(r'^version\s*=\s*"([^"]+)"', text, re.M)
    assert match, "pyproject.toml declares no static version"
    return match.group(1)


def test_the_two_files_agree() -> None:
    assert epy_export.__version__ == _declared()


def test_it_is_a_release_number() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", epy_export.__version__)


def test_the_changelog_has_a_heading_for_it() -> None:
    # A tag whose changelog says "Unreleased" is a release nobody can
    # read the notes for.
    changelog = (ROOT / "CHANGELOG.md").read_text(encoding="utf-8")
    assert f"## [{epy_export.__version__}]" in changelog
