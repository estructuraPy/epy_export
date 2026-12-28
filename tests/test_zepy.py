"""The suite-wide .zepy package: pack, verify, unpack and read."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest

from epy_export import zepy


def _folder(tmp_path: Path) -> Path:
    folder = tmp_path / "report"
    folder.mkdir()
    (folder / "report.md").write_bytes(b"# Report\n")
    (folder / "figures").mkdir()
    (folder / "figures" / "one.png").write_bytes(b"png")
    return folder


def test_pack_records_every_member_and_manifest_first(
    tmp_path: Path,
) -> None:
    """The manifest is the first entry and names every payload."""
    folder = _folder(tmp_path)
    target = tmp_path / "nested" / "case.zepy"
    result = zepy.pack(
        folder,
        target,
        kind="book",
        app="epy_books",
        title="Case",
        store="case.kepy",
        views=("draft",),
        formats=("pdf",),
        version="1.2.3",
        metadata={"client": "ACME"},
    )
    assert result == target
    with zipfile.ZipFile(target) as archive:
        names = archive.namelist()
    assert names[0] == zepy.MANIFEST_NAME
    manifest = zepy.read_manifest(target)
    assert manifest["format"] == "zepy"
    assert manifest["format_version"] == zepy.FORMAT_VERSION
    assert manifest["kind"] == "book"
    assert manifest["app"] == "epy_books"
    assert manifest["project"] == "Case"
    assert manifest["store"] == "case.kepy"
    assert manifest["views"] == ["draft"]
    assert manifest["formats"] == ["pdf"]
    assert manifest["version"] == "1.2.3"
    assert manifest["client"] == "ACME"
    assert set(manifest["files"]) == {
        "figures/one.png",
        "report.md",
    }
    assert manifest["files"]["report.md"]["bytes"] == 9


def test_pack_skips_manifest_archives_and_caches(tmp_path: Path) -> None:
    """A repacked folder never carries the previous package or caches."""
    folder = _folder(tmp_path)
    (folder / "old.zepy").write_bytes(b"old")
    (folder / "case.part").write_bytes(b"part")
    (folder / "zepy.json").write_text("{}", encoding="utf-8")
    (folder / "__pycache__").mkdir()
    (folder / "__pycache__" / "x.pyc").write_bytes(b"x")
    target = zepy.pack(folder, tmp_path / "case.zepy")
    manifest = zepy.read_manifest(target)
    assert set(manifest["files"]) == {
        "figures/one.png",
        "report.md",
    }


def test_pack_refuses_a_missing_folder(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError, match="folder not found"):
        zepy.pack(tmp_path / "gone", tmp_path / "case.zepy")


def test_pack_cleans_the_partial_file_when_the_rename_fails(
    tmp_path: Path,
) -> None:
    """A failed pack leaves no .part behind."""
    folder = _folder(tmp_path)
    blocked = tmp_path / "blocked.zepy"
    blocked.mkdir()
    with pytest.raises(OSError):
        zepy.pack(folder, blocked)
    assert not (tmp_path / "blocked.zepy.part").exists()


def test_the_manifest_keeps_each_file_on_one_line(tmp_path: Path) -> None:
    folder = tmp_path / "case"
    folder.mkdir()
    (folder / "report.md").write_text("# R", encoding="utf-8")
    target = zepy.pack(folder, tmp_path / "case.zepy")
    with zipfile.ZipFile(target) as handle:
        lines = handle.read(zepy.MANIFEST_NAME).decode("utf-8").splitlines()
    assert any('"report.md"' in line and "{" in line for line in lines)


def test_read_manifest_refuses_a_package_without_a_manifest(
    tmp_path: Path,
) -> None:
    archive = tmp_path / "empty.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr("a.txt", "x")
    with pytest.raises(ValueError, match="missing"):
        zepy.read_manifest(archive)


def test_read_manifest_refuses_a_non_zip(tmp_path: Path) -> None:
    archive = tmp_path / "broken.zepy"
    archive.write_text("not a zip", encoding="utf-8")
    with pytest.raises(ValueError, match="not a readable"):
        zepy.read_manifest(archive)


def test_read_manifest_refuses_a_non_object(tmp_path: Path) -> None:
    archive = tmp_path / "list.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(zepy.MANIFEST_NAME, "[]")
    with pytest.raises(ValueError, match="does not contain a manifest"):
        zepy.read_manifest(archive)


def test_read_manifest_refuses_a_foreign_format(tmp_path: Path) -> None:
    archive = tmp_path / "foreign.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(zepy.MANIFEST_NAME, '{"format": "other"}')
    with pytest.raises(ValueError, match="does not contain a zepy"):
        zepy.read_manifest(archive)


def _manifest(files: object) -> str:
    return json.dumps({"format": "zepy", "files": files})


def test_verify_accepts_an_intact_package(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    assert zepy.verify(archive) == []


def test_verify_refuses_a_non_object_files_entry(tmp_path: Path) -> None:
    archive = tmp_path / "case.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(zepy.MANIFEST_NAME, _manifest([]))
    assert zepy.verify(archive) == ["manifest files is not an object"]


def test_verify_names_a_missing_member(tmp_path: Path) -> None:
    archive = tmp_path / "case.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(
            zepy.MANIFEST_NAME,
            _manifest({"a.txt": {"bytes": 1, "sha256": "x"}}),
        )
    assert "a.txt: named in the manifest, missing" in zepy.verify(archive)


def test_verify_names_a_size_mismatch(tmp_path: Path) -> None:
    archive = tmp_path / "case.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(
            zepy.MANIFEST_NAME,
            _manifest({"a.txt": {"bytes": 99, "sha256": "x"}}),
        )
        handle.writestr("a.txt", "x")
    problems = zepy.verify(archive)
    assert any("bytes, manifest says 99" in item for item in problems)


def test_verify_names_a_digest_mismatch(tmp_path: Path) -> None:
    archive = tmp_path / "case.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(
            zepy.MANIFEST_NAME,
            _manifest({"a.txt": {"bytes": 1, "sha256": "not-it"}}),
        )
        handle.writestr("a.txt", "x")
    problems = zepy.verify(archive)
    assert any("contents differ" in item for item in problems)


def test_verify_names_an_extra_member(tmp_path: Path) -> None:
    archive = tmp_path / "case.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(zepy.MANIFEST_NAME, _manifest({}))
        handle.writestr("extra.txt", "x")
    assert "extra.txt: present, not named in the manifest" in (
        zepy.verify(archive)
    )


def test_unpack_extracts_a_verified_package(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    output = tmp_path / "case"
    result = zepy.unpack(archive, output)
    assert result == output
    assert (output / "report.md").read_text(encoding="utf-8") == "# Report\n"
    assert (output / "figures" / "one.png").read_bytes() == b"png"


def test_unpack_accepts_an_empty_existing_folder(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    output = tmp_path / "case"
    output.mkdir()
    assert zepy.unpack(archive, output) == output
    assert (output / "report.md").is_file()


def test_unpack_refuses_a_non_empty_folder(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    output = tmp_path / "case"
    output.mkdir()
    (output / "keep.txt").write_text("keep", encoding="utf-8")
    with pytest.raises(FileExistsError, match="not empty"):
        zepy.unpack(archive, output)


def test_unpack_refuses_an_unsafe_member(tmp_path: Path) -> None:
    archive = tmp_path / "unsafe.zepy"
    payload = b"escape"
    import hashlib

    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(
            zepy.MANIFEST_NAME,
            _manifest(
                {
                    "../escape.txt": {
                        "bytes": len(payload),
                        "sha256": hashlib.sha256(payload).hexdigest(),
                    }
                }
            ),
        )
        handle.writestr("../escape.txt", payload)
    with pytest.raises(ValueError, match="unsafe member"):
        zepy.unpack(archive, tmp_path / "safe")


def test_unpack_refuses_a_package_that_fails_its_intact_check(
    tmp_path: Path,
) -> None:
    """A package whose bytes disagree with its manifest is not unpacked."""
    archive = tmp_path / "damaged.zepy"
    with zipfile.ZipFile(archive, "w") as handle:
        handle.writestr(
            zepy.MANIFEST_NAME,
            _manifest({"a.txt": {"bytes": 99, "sha256": "x"}}),
        )
        handle.writestr("a.txt", "x")
    with pytest.raises(ValueError, match="not intact"):
        zepy.unpack(archive, tmp_path / "out")


def test_open_folder_reuses_a_materialised_folder(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    materialised = tmp_path / "case"
    materialised.mkdir()
    (materialised / "x.txt").write_text("x", encoding="utf-8")
    assert zepy.open_folder(archive) == materialised


def test_open_folder_extracts_beside_the_archive(tmp_path: Path) -> None:
    folder = _folder(tmp_path)
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    result = zepy.open_folder(archive)
    assert result == tmp_path / "case"
    assert (result / "report.md").is_file()


def test_first_markdown_prefers_the_known_names(tmp_path: Path) -> None:
    folder = tmp_path / "case"
    folder.mkdir()
    (folder / "a.md").write_text("# a\n", encoding="utf-8")
    (folder / "report.md").write_text("# report\n", encoding="utf-8")
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    assert zepy.first_markdown(archive).name == "report.md"


def test_first_markdown_falls_back_to_the_first_sorted(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "case"
    folder.mkdir()
    (folder / "z.md").write_text("# z\n", encoding="utf-8")
    (folder / "a.md").write_text("# a\n", encoding="utf-8")
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    assert zepy.first_markdown(archive).name == "a.md"


def test_first_markdown_refuses_a_package_without_markdown(
    tmp_path: Path,
) -> None:
    folder = tmp_path / "case"
    folder.mkdir()
    (folder / "figure.png").write_bytes(b"png")
    archive = zepy.pack(folder, tmp_path / "case.zepy")
    with pytest.raises(ValueError, match="no Markdown"):
        zepy.first_markdown(archive)


def test_pack_leaves_out_what_the_caller_excludes_and_records_it(
    tmp_path: Path,
) -> None:
    folder = _folder(tmp_path)
    (folder / "internal").mkdir()
    (folder / "internal" / "cache.bin").write_bytes(b"x")
    (folder / "internal" / "deep").mkdir()
    (folder / "internal" / "deep" / "more.bin").write_bytes(b"y")
    (folder / "notes.tmp").write_bytes(b"z")
    target = zepy.pack(
        folder,
        tmp_path / "case.zepy",
        exclude=["internal/*", "*.tmp"],
    )
    manifest = zepy.read_manifest(target)
    assert sorted(manifest["files"]) == ["figures/one.png", "report.md"]
    assert manifest["exclude"] == ["internal/*", "*.tmp"]
    assert manifest["excluded"] == [
        "internal/cache.bin",
        "internal/deep/more.bin",
        "notes.tmp",
    ]
    with zipfile.ZipFile(target) as archive:
        assert not any(n.startswith("internal") for n in archive.namelist())
    assert zepy.verify(target) == []


def test_pack_excludes_nothing_unless_the_caller_says_so(
    tmp_path: Path,
) -> None:
    target = zepy.pack(_folder(tmp_path), tmp_path / "case.zepy")
    manifest = zepy.read_manifest(target)
    assert manifest["exclude"] == [] and manifest["excluded"] == []
    assert sorted(manifest["files"]) == ["figures/one.png", "report.md"]
