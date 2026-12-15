"""Named templates: save, list, load and delete, in the app's namespace."""

from __future__ import annotations

from pathlib import Path

import pytest

from epy_export._core._files import _templates as t


def test_a_template_round_trips_as_a_single_line_leaf(tmp_path: Path) -> None:
    data = {"header": "H", "cover": True}
    t.save_template("epy_x", "House style", data, tmp_path)

    assert t.list_templates("epy_x", tmp_path) == ["House style"]
    assert t.load_template("epy_x", "House style", tmp_path) == {
        "header": "H",
        "cover": True,
    }
    text = (tmp_path / "House style.json").read_text(encoding="utf-8")
    assert "\n" not in text and text.startswith('{"header": "H", ')


def test_the_name_is_sanitized_into_a_file_stem(tmp_path: Path) -> None:
    t.save_template("epy_x", "a/b*c", {"k": 1}, tmp_path)

    assert t.list_templates("epy_x", tmp_path) == ["abc"]
    assert t.load_template("epy_x", "a/b*c", tmp_path) == {"k": 1}


def test_a_name_with_no_usable_character_is_refused(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="usable character"):
        t.save_template("epy_x", "///", {}, tmp_path)


def test_a_missing_template_is_refused_by_name(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="'ghost'"):
        t.load_template("epy_x", "ghost", tmp_path)


def test_deleting_removes_it_and_a_second_delete_is_silent(
    tmp_path: Path,
) -> None:
    t.save_template("epy_x", "gone", {}, tmp_path)

    t.delete_template("epy_x", "gone", tmp_path)
    t.delete_template("epy_x", "gone", tmp_path)

    assert t.list_templates("epy_x", tmp_path) == []


def test_a_directory_that_does_not_exist_lists_nothing(
    tmp_path: Path,
) -> None:
    assert t.list_templates("epy_x", tmp_path / "absent") == []


def test_the_default_directory_is_the_apps_own_config_namespace() -> None:
    first = t._config_base_dir("epy_reports")
    second = t._config_base_dir("epy_slides")

    assert first.parts[-2:] == ("epy_reports", "templates")
    assert second.parts[-2:] == ("epy_slides", "templates")
    assert first.parent.parent == second.parent.parent


def test_without_a_base_dir_the_config_location_is_used(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(t, "_config_base_dir", lambda app: tmp_path / app)

    t.save_template("epy_x", "n", {"a": 1})

    assert (tmp_path / "epy_x" / "n.json").is_file()
