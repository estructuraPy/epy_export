"""The kepy store's version history, content, diffs and restore."""

from __future__ import annotations

from pathlib import Path

import epy_kepygit as kepygit  # noqa: E402 - the sibling this store is versioned by
import pytest

from epy_export._core._files import _versions as v


@pytest.fixture
def store(tmp_path: Path) -> Path:
    db = tmp_path / "doc.kepy"
    with kepygit.KepyGit(db) as git:
        git.commit("a.md", "one\n", author="Ana")
        git.commit("a.md", "one\ntwo\n", author="Ana")
    return db


def test_the_history_lists_every_version_with_its_fields(store: Path) -> None:
    history = v.versions(store, "a.md")

    assert [h["version"] for h in history] == [1, 2]
    assert set(history[0]) == {"version", "sha256", "created_at", "changed"}


def test_a_version_has_its_full_text_and_diffs(store: Path) -> None:
    assert v.content(store, "a.md", 1) == "one\n"
    assert "+two" in v.diff(store, "a.md", 1, 2)
    assert "+two" in v.version_diff(store, "a.md", 2)


def test_restoring_appends_a_new_version_with_the_old_text(
    store: Path,
) -> None:
    number = v.restore(store, "a.md", 1, author="Luis")

    assert number == 3
    assert v.content(store, "a.md", 3) == "one\n"


def test_a_namespaced_document_is_restored_through_its_owner(
    tmp_path: Path,
) -> None:
    db = tmp_path / "p.kepy"
    with kepygit.ProjectStore(db, library="epy_units", author="Ana") as s:
        s.write("preferences", {"length": "m"})
        s.write("preferences", {"length": "mm"})

    number = v.restore(db, "epy_units/preferences", 1, author="Luis")

    with kepygit.ProjectStore(db, library="epy_units") as s:
        assert number == 3
        assert s.read("epy_units/preferences") == {"length": "m"}
        assert s.versions("epy_units/preferences")[-1].author == "Luis"


def test_restoring_without_an_author_is_refused_by_name(store: Path) -> None:
    with pytest.raises(ValueError, match="needs the author"):
        v.restore(store, "a.md", 1, author=" ")
