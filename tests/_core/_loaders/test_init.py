"""The shipped configuration is discovered, overlaid and refused by name."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from epy_export._core import _loaders
from epy_export._core._loaders import read_config, read_setting


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setenv("EPY_EXPORT_CONFIG_HOME", str(tmp_path))
    return tmp_path


def test_a_shipped_entry_is_read_by_name(home: Path) -> None:
    assert "label_pattern" in read_setting("snippets")


def test_a_missing_entry_is_refused_by_name(home: Path) -> None:
    with pytest.raises(FileNotFoundError, match="_settings/nothing_here"):
        read_setting("nothing_here")


def test_an_entry_the_user_added_is_available(home: Path) -> None:
    folder = home / "_templates"
    folder.mkdir()
    (folder / "my_template.epyson").write_text(
        json.dumps({"template_id": "my_template"}), encoding="utf-8"
    )
    assert read_config("_templates", "my_template") == {
        "template_id": "my_template"
    }


def test_a_removed_entry_is_refused_only_for_itself(home: Path) -> None:
    folder = home / "_settings"
    folder.mkdir()
    (folder / "snippets.removed").write_text("", encoding="utf-8")
    with pytest.raises(FileNotFoundError, match="_settings/snippets"):
        read_setting("snippets")
    assert "sections_member" in read_setting("project_package")


def test_an_entry_that_is_not_an_object_is_refused(
    monkeypatch: pytest.MonkeyPatch, home: Path
) -> None:
    monkeypatch.setattr(_loaders.store(), "read_file", lambda path: [1])
    with pytest.raises(ValueError, match="JSON object"):
        read_setting("snippets")


def test_every_shipped_entry_opens_with_its_folder_id_key(home: Path) -> None:
    """Each ``_config/<folder>/<stem>.epyson`` starts with ``<singular>_id``.

    Its value is the stem. The store's own reader checks the convention, so a
    file that breaks it is refused there by name.
    """
    store = _loaders.store()
    entries = [
        (folder, stem)
        for folder, stems in store.catalogue().items()
        for stem in stems
    ]

    assert entries
    for folder, stem in entries:
        assert store.read_config(folder, stem)
