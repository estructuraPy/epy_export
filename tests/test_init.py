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

import ast
import re
from pathlib import Path

import pytest

import epy_export
from epy_export._core._runtimes import pin_system_icu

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


SRC = ROOT / "src"
_DOTTED = re.compile(r"epy_[a-z0-9_]+(?:\.[A-Za-z0-9_]+)+")


def _is_private_sibling(dotted: str) -> bool:
    """Whether ``dotted`` names a private part of a library other than this."""
    head, *rest = dotted.split(".")
    return (
        head.startswith("epy_")
        and head != "epy_export"
        and any(part.startswith("_") for part in rest)
    )


def _private_references(source: str) -> list[str]:
    """Return the private sibling paths ``source`` imports or names.

    Looks at ``import`` and ``from ... import`` statements and at every
    string constant that is a bare dotted path, which is how a backend is
    reached by name at call time. Docstrings are prose, not references.
    """
    tree = ast.parse(source)
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(
            node,
            (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef),
        )
        and node.body
        and isinstance(node.body[0], ast.Expr)
        and isinstance(node.body[0].value, ast.Constant)
    }
    found: list[str] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            found += [a.name for a in node.names]
        elif isinstance(node, ast.ImportFrom) and node.level == 0:
            found.append(node.module or "")
        elif (
            isinstance(node, ast.Constant)
            and isinstance(node.value, str)
            and id(node) not in docstrings
            and _DOTTED.fullmatch(node.value)
        ):
            found.append(node.value)
    return [name for name in found if _is_private_sibling(name)]


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("import epy_docs._core._quarto", ["epy_docs._core._quarto"]),
        ("from epy_reports._core import x", ["epy_reports._core"]),
        ("from epy_docs.epy_suite_connect import x", []),
        ("import epy_docs", []),
        ("from epy_export._core import x", []),
        ("from . import _core", []),
        (
            'load_backend("epy_slides._core._export", why="x")',
            ["epy_slides._core._export"],
        ),
        ('load_backend("epy_docs.epy_suite_connect", why="x")', []),
        ('"""See epy_docs._core._quarto for the old way."""', []),
        ('def f():\n    "epy_docs._core._quarto"\n    return 1', []),
        ('x = "epy_docs is a sibling"', []),
    ],
)
def test_the_private_path_guard_sees_what_it_should(
    source: str, expected: list[str]
) -> None:
    assert _private_references(source) == expected


def test_no_source_file_imports_a_private_path_of_a_sibling_library() -> None:
    # The suite forbids one library reaching another through a private
    # path: a sibling is reached through its epy_suite_connect door or its
    # public names, never through an underscore module.
    offenders = {
        path.relative_to(ROOT).as_posix(): hits
        for path in sorted(SRC.rglob("*.py"))
        if (hits := _private_references(path.read_text(encoding="utf-8")))
    }

    assert offenders == {}
