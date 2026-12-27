"""The one-project .zepy: sections with history, plus their deliverables."""

from __future__ import annotations

import json
import sqlite3
import zipfile
from contextlib import closing
from pathlib import Path

import epy_kepygit as kepygit  # noqa: E402 - the sibling the sections are versioned by
import pytest

from epy_export import zepy
from epy_export._core._files import _package as pkg


def _commit(git, path: str, text: str) -> None:
    """Record one version with the author a real revision always carries."""
    git.commit(path, text, author="Ana")


@pytest.fixture
def project(tmp_path: Path) -> tuple[Path, Path]:
    """A synthetic project: outreach-like and quoting-like sections."""
    assets = tmp_path / "deliverables"
    (assets / "quotes").mkdir(parents=True)
    (assets / "quotes" / "offer.pdf").write_bytes(b"%PDF synthetic offer")
    (assets / "answer.md").write_bytes(b"# Synthetic answer\n")
    kepy = tmp_path / "case.kepy"
    with kepygit.KepyGit(kepy) as git:
        _commit(
            git,
            "outreach.json",
            json.dumps({"clients": {"c1": {"deliverables": ["answer.md"]}}}),
        )
        _commit(
            git,
            "outreach.json",
            json.dumps(
                {"clients": {"c1": {"deliverables": ["answer.md"]}, "c2": {}}}
            ),
        )
        _commit(
            git,
            "quoting.json",
            json.dumps(
                {
                    "quotes": [
                        {"assets": "quotes/offer.pdf"},
                        {"assets": ["answer.md"]},
                    ]
                }
            ),
        )
        _commit(git, "notes.txt", "plain, not JSON\n")
    return kepy, assets


def test_a_round_trip_returns_what_kepygit_holds(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    out = pkg.package_project(
        kepy, tmp_path / "out" / "case.zepy", assets_root=assets,
        title="Synthetic", app="test",
    )

    back = pkg.read_project_package(out)

    with kepygit.KepyGit(kepy) as git:
        assert sorted(back["documents"]) == git.paths()
        for name, document in back["documents"].items():
            held = git.versions(name)
            assert document["latest"] == held[-1].version
            assert [v["version"] for v in document["versions"]] == [
                h.version for h in held
            ]
            assert [v["sha256"] for v in document["versions"]] == [
                h.sha256 for h in held
            ]
            assert [v["text"] for v in document["versions"]] == [
                git.content(name, h.version) for h in held
            ]
    assert back["schema_version"] == pkg.schema_version() == 2
    assert (back["title"], back["app"]) == ("Synthetic", "test")
    listing = {a["path"]: a for a in back["assets"]}
    assert sorted(listing) == ["answer.md", "quotes/offer.pdf"]
    assert listing["answer.md"]["referenced_by"] == [
        "outreach.json",
        "quoting.json",
    ]
    assert listing["quotes/offer.pdf"]["bytes"] == len(b"%PDF synthetic offer")
    assert zepy.verify(out) == []


def test_sections_can_be_narrowed_and_need_no_assets_root(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, _ = project
    out = pkg.package_project(
        kepy, tmp_path / "n.zepy", sections=["notes.txt"]
    )

    back = pkg.read_project_package(out)

    assert list(back["documents"]) == ["notes.txt"]
    assert back["assets"] == []


def test_undeclared_paths_are_refused_by_name(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    with pytest.raises(pkg.PackageError, match="project .kepy"):
        pkg.package_project(None, tmp_path / "a.zepy")
    with pytest.raises(pkg.PackageError, match="target .zepy"):
        pkg.package_project(kepy, "")
    with pytest.raises(pkg.PackageError, match="assets_root"):
        pkg.package_project(kepy, tmp_path / "a.zepy")
    with pytest.raises(pkg.PackageError, match="project .zepy"):
        pkg.read_project_package(None)
    assert assets.is_dir()


def test_bad_targets_and_sections_are_refused(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    with pytest.raises(pkg.PackageError, match="must end in .zepy"):
        pkg.package_project(kepy, tmp_path / "a.zip", assets_root=assets)
    with pytest.raises(pkg.PackageError, match="not found"):
        pkg.package_project(
            tmp_path / "none.kepy", tmp_path / "a.zepy", assets_root=assets
        )
    with pytest.raises(pkg.PackageError, match="'ghost'"):
        pkg.package_project(
            kepy, tmp_path / "a.zepy", assets_root=assets, sections=["ghost"]
        )


def test_a_missing_deliverable_is_refused_by_name(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    (assets / "answer.md").unlink()

    with pytest.raises(pkg.PackageError, match="'answer.md'.*'outreach.json'"):
        pkg.package_project(kepy, tmp_path / "a.zepy", assets_root=assets)

    assert not (tmp_path / "a.zepy").exists()


@pytest.mark.parametrize("bad", ["../x.pdf", "/abs.pdf", "", "\\win.pdf"])
def test_an_escaping_reference_is_refused(
    bad: str, tmp_path: Path
) -> None:
    kepy = tmp_path / "e.kepy"
    with kepygit.KepyGit(kepy) as git:
        _commit(git, "s.json", json.dumps({"deliverables": [bad]}))

    with pytest.raises(pkg.PackageError, match="relative to assets_root"):
        pkg.package_project(kepy, tmp_path / "e.zepy", assets_root=tmp_path)


def test_a_reference_key_must_hold_paths(tmp_path: Path) -> None:
    kepy = tmp_path / "e.kepy"
    with kepygit.KepyGit(kepy) as git:
        _commit(git, "s.json", json.dumps({"deliverables": 3}))

    with pytest.raises(pkg.PackageError, match="'deliverables'"):
        pkg.package_project(kepy, tmp_path / "e.zepy", assets_root=tmp_path)


def test_the_reader_refuses_what_is_not_a_project_package(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    plain = tmp_path / "plain"
    plain.mkdir()
    (plain / "a.md").write_text("x", encoding="utf-8")
    report = zepy.pack(plain, tmp_path / "report.zepy")
    with pytest.raises(pkg.PackageError, match="not a project package"):
        pkg.read_project_package(report)

    old = zepy.pack(
        plain, tmp_path / "old.zepy", kind="project",
        metadata={"schema_version": 99},
    )
    with pytest.raises(pkg.PackageError, match="schema 99"):
        pkg.read_project_package(old)

    junk = tmp_path / "junk.zepy"
    junk.write_bytes(b"not a zip")
    with pytest.raises(pkg.PackageError, match="not a readable"):
        pkg.read_project_package(junk)

    good = pkg.package_project(kepy, tmp_path / "g.zepy", assets_root=assets)
    tampered = tmp_path / "t.zepy"
    with zipfile.ZipFile(good) as src, zipfile.ZipFile(tampered, "w") as dst:
        for info in src.infolist():
            data = src.read(info.filename)
            if info.filename == "assets/answer.md":
                data = b"changed"
            dst.writestr(info.filename, data)
    with pytest.raises(pkg.PackageError, match="not intact"):
        pkg.read_project_package(tampered)


def test_scalars_are_skipped_and_a_repeated_reference_counts_once(
    tmp_path: Path,
) -> None:
    (tmp_path / "a.md").write_bytes(b"a")
    kepy = tmp_path / "r.kepy"
    with kepygit.KepyGit(kepy) as git:
        _commit(
            git,
            "s.json",
            json.dumps({"n": 5, "deliverables": ["a.md", "a.md"]}),
        )

    back = pkg.read_project_package(
        pkg.package_project(kepy, tmp_path / "r.zepy", assets_root=tmp_path)
    )

    assert [a["referenced_by"] for a in back["assets"]] == [["s.json"]]


def test_package_restore_package_is_stable(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    first = pkg.package_project(kepy, tmp_path / "1.zepy", assets_root=assets)
    new_assets = tmp_path / "restored_assets"

    rebuilt = pkg.restore_project_package(
        first, tmp_path / "re" / "case.kepy", new_assets
    )
    second = pkg.package_project(
        rebuilt, tmp_path / "2.zepy", assets_root=new_assets
    )

    one, two = (pkg.read_project_package(z) for z in (first, second))
    for name, document in one["documents"].items():
        other = two["documents"][name]
        assert document["latest"] == other["latest"]
        for left, right in zip(
            document["versions"], other["versions"], strict=True
        ):
            for key in ("version", "sha256", "changed", "author", "text"):
                assert left[key] == right[key]
    assert one["assets"] == two["assets"]
    assert (new_assets / "quotes" / "offer.pdf").read_bytes() == (
        assets / "quotes" / "offer.pdf"
    ).read_bytes()


def test_restore_refuses_overwrites_and_undeclared_paths(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    z = pkg.package_project(kepy, tmp_path / "1.zepy", assets_root=assets)
    with pytest.raises(pkg.PackageError, match="project .zepy"):
        pkg.restore_project_package(None, tmp_path / "x.kepy", tmp_path)
    with pytest.raises(pkg.PackageError, match="target .kepy"):
        pkg.restore_project_package(z, None, tmp_path)
    with pytest.raises(pkg.PackageError, match="assets_root"):
        pkg.restore_project_package(z, tmp_path / "x.kepy", None)
    with pytest.raises(pkg.PackageError, match="case.kepy already exists"):
        pkg.restore_project_package(z, kepy, tmp_path / "fresh")
    with pytest.raises(pkg.PackageError, match="never overwrites a deliv"):
        pkg.restore_project_package(z, tmp_path / "new.kepy", assets)
    assert not (tmp_path / "new.kepy").exists()


def test_the_author_of_each_version_travels_with_the_package(
    project: tuple[Path, Path], tmp_path: Path
) -> None:
    kepy, assets = project
    z = pkg.package_project(kepy, tmp_path / "a.zepy", assets_root=assets)
    back = pkg.read_project_package(z)
    authors = {
        v["author"]
        for doc in back["documents"].values()
        for v in doc["versions"]
    }
    assert authors == {"Ana"}


def _tables(db: Path) -> dict[str, tuple[str, list[tuple]]]:
    """Every table of a store: its declaration and its rows."""
    with closing(sqlite3.connect(db)) as conn:
        declared = conn.execute(
            "SELECT name, sql FROM sqlite_master WHERE type = 'table'"
        ).fetchall()
        return {
            name: (
                sql,
                sorted(
                    conn.execute(f'SELECT * FROM "{name}"').fetchall(),
                    key=repr,
                ),
            )
            for name, sql in declared
        }


def _full_store(tmp_path: Path) -> Path:
    """A store with state rows, a namespaced document and an asset."""
    kepy = tmp_path / "full.kepy"
    with kepygit.ProjectStore(
        kepy, library="epy_quoting", author="Ana"
    ) as store:
        store.write("offer", {"total": 1})
        store.write("offer", {"total": 2})
        store.put_asset("letter", b"%PDF synthetic letter", "application/pdf")
    with closing(sqlite3.connect(kepy)) as conn:
        conn.execute("CREATE TABLE state (key TEXT PRIMARY KEY, value BLOB)")
        conn.executemany(
            "INSERT INTO state VALUES (?, ?)",
            [("model", b"\x00\x01model"), ("boq", b"rows"), ("quote", None)],
        )
        conn.commit()
    return kepy


def test_every_table_of_the_store_survives_the_round_trip(
    tmp_path: Path,
) -> None:
    kepy = _full_store(tmp_path)

    z = pkg.package_project(kepy, tmp_path / "f.zepy")
    back = pkg.restore_project_package(
        z, tmp_path / "back" / "full.kepy", tmp_path / "a"
    )

    assert {"state", "kepy_versions", "kepy_blobs", "kepy_assets"} <= set(
        _tables(kepy)
    )
    assert _tables(back) == _tables(kepy)


def test_a_narrowed_package_carries_only_its_sections(
    tmp_path: Path,
) -> None:
    kepy = _full_store(tmp_path)

    z = pkg.package_project(
        kepy, tmp_path / "n.zepy", sections=["epy_quoting/offer"]
    )
    back = pkg.restore_project_package(
        z, tmp_path / "n.kepy", tmp_path / "a"
    )

    tables = _tables(back)
    assert set(tables) == {"kepy_versions", "kepy_blobs", "kepy_assets"}
    assert tables["kepy_assets"][1] == []
    assert [r for r in tables["kepy_versions"][1]] == [
        r
        for r in _tables(kepy)["kepy_versions"][1]
        if r[0] == "epy_quoting/offer"
    ]
    member = tmp_path / "member.kepy"
    with zipfile.ZipFile(z) as archive:
        member.write_bytes(archive.read("project.kepy"))
    assert b"synthetic letter" not in member.read_bytes()
    assert b"\x00\x01model" not in member.read_bytes()


def test_a_narrowed_package_keeps_the_assets_its_sections_name(
    tmp_path: Path,
) -> None:
    kepy = _full_store(tmp_path)

    z = pkg.package_project(
        kepy, tmp_path / "l.zepy", sections=["epy_quoting/letter"]
    )
    back = pkg.restore_project_package(
        z, tmp_path / "l.kepy", tmp_path / "a"
    )

    with kepygit.ProjectStore(back, library="epy_quoting") as store:
        assert store.read_asset("epy_quoting/letter") == (
            b"%PDF synthetic letter"
        )


def test_a_file_that_is_not_a_store_is_refused_by_name(
    tmp_path: Path,
) -> None:
    junk = tmp_path / "junk.kepy"
    junk.write_bytes(b"this is not a database, " * 64)

    with pytest.raises(pkg.PackageError, match="junk.kepy is not a .kepy"):
        pkg.package_project(junk, tmp_path / "j.zepy")
