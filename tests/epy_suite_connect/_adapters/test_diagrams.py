"""The diagram owner binding refuses by name what the owner lacks."""

from __future__ import annotations

import sys
from types import ModuleType

import pytest

from epy_export._core._markdown_writers._diagrams import DiagramError
from epy_export.epy_suite_connect._adapters import _diagrams as binding


def _owner(names: tuple[str, ...]) -> ModuleType:
    module = ModuleType(binding.OWNER_MODULE)
    for name in names:
        setattr(module, name, lambda *args: None)
    return module


def test_the_owner_module_is_returned_when_every_name_is_published(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _owner(binding.REQUIRED_NAMES)
    monkeypatch.setitem(sys.modules, binding.OWNER_MODULE, module)

    assert binding.diagram_owner() is module


def test_missing_names_are_refused_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _owner(binding.REQUIRED_NAMES[:3])
    monkeypatch.setitem(sys.modules, binding.OWNER_MODULE, module)

    with pytest.raises(DiagramError, match="diagram_validate.*diagram_html"):
        binding.diagram_owner()


def test_an_unreachable_owner_is_refused_by_module_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setitem(sys.modules, binding.OWNER_MODULE, None)

    with pytest.raises(DiagramError, match="epy_docs.epy_suite_connect"):
        binding.diagram_owner()


def test_the_image_owner_also_needs_diagram_write(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = _owner(binding.REQUIRED_NAMES)
    monkeypatch.setitem(sys.modules, binding.OWNER_MODULE, module)

    with pytest.raises(DiagramError, match="diagram_write"):
        binding.diagram_image_owner()
    module.diagram_write = lambda *args: None  # type: ignore[attr-defined]
    assert binding.diagram_image_owner() is module


def test_an_owner_without_diagram_kind_of_is_refused_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    names = tuple(n for n in binding.REQUIRED_NAMES if n != "diagram_kind_of")
    monkeypatch.setitem(sys.modules, binding.OWNER_MODULE, _owner(names))

    assert "diagram_kind_of" in binding.REQUIRED_NAMES
    with pytest.raises(DiagramError, match="diagram_kind_of"):
        binding.diagram_owner()
