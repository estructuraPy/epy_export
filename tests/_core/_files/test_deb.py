"""The Debian ``ar`` container and ``tar`` members."""

from __future__ import annotations

import io
import tarfile
from pathlib import Path

import pytest

from epy_export._core._files import _deb


def test_an_ar_header_is_sixty_bytes() -> None:
    header = _deb.ar_header("debian-binary", 4)
    assert len(header) == 60
    assert header.startswith(b"debian-binary ")
    assert header.endswith(b"`\n")


def test_a_header_that_is_not_sixty_bytes_is_refused() -> None:
    with pytest.raises(ValueError, match="wrong length"):
        _deb.ar_header("x" * 40, 1)


def test_an_odd_member_is_padded() -> None:
    assert _deb.ar_pad(b"abc") == b"abc\n"
    assert _deb.ar_pad(b"ab") == b"ab"


def test_an_archive_reads_back_its_members(tmp_path: Path) -> None:
    deb = tmp_path / "x.deb"
    _deb.write_ar(deb, [("debian-binary", b"2.0\n"), ("odd", b"abc")])
    assert _deb.describe_deb(deb) == [("debian-binary", 4), ("odd", 3)]


def test_a_wrong_magic_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "bad.deb"
    bad.write_bytes(b"not-an-ar")
    with pytest.raises(ValueError, match="Bad ar magic"):
        _deb.describe_deb(bad)


def test_a_truncated_header_is_refused(tmp_path: Path) -> None:
    bad = tmp_path / "cut.deb"
    bad.write_bytes(_deb.AR_MAGIC + b"short")
    with pytest.raises(ValueError, match="Truncated"):
        _deb.describe_deb(bad)


def _members(buf: io.BytesIO) -> dict[str, tarfile.TarInfo]:
    buf.seek(0)
    with tarfile.open(fileobj=buf) as tf:
        return {m.name: m for m in tf.getmembers()}


def test_tar_entries_carry_their_mode() -> None:
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        _deb.tar_add_data(tf, "./bin/run", b"x", mode=0o755)
        _deb.tar_add_data(tf, "./doc", b"y")
        _deb.tar_add_dir(tf, "./usr")
    members = _members(buf)
    assert members["./bin/run"].mode == 0o755
    assert members["./doc"].mode == 0o644
    assert members["./usr"].isdir()
    assert members["./usr"].mode == 0o755


def test_a_tree_skips_caches_and_the_tooling_folder(tmp_path: Path) -> None:
    pkg = tmp_path / "pkg"
    (pkg / "sub").mkdir(parents=True)
    (pkg / "sub" / "mod.py").write_text("x = 1\n", encoding="utf-8")
    (pkg / "sub" / "mod.pyc").write_bytes(b"\0")
    (pkg / "__pycache__").mkdir()
    (pkg / "__pycache__" / "a.cpython-310.pyc").write_bytes(b"\0")
    (pkg / "tooling").mkdir()
    (pkg / "tooling" / "build.py").write_text("y = 2\n", encoding="utf-8")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w") as tf:
        _deb.tar_add_tree(tf, pkg, "./usr/lib/app", skip=pkg / "tooling")
    assert sorted(_members(buf)) == [
        "./usr/lib/app/sub",
        "./usr/lib/app/sub/mod.py",
    ]


def test_the_report_names_every_member(tmp_path: Path) -> None:
    deb = tmp_path / "x.deb"
    _deb.write_ar(deb, [("debian-binary", b"2.0\n"), ("data.tar.gz", b"abcd")])
    report = _deb.verify_deb(deb)
    assert "ar members in x.deb" in report
    assert "debian-binary" in report
    assert "data.tar.gz" in report
    assert report.endswith("(structure OK)")


def test_the_report_refuses_a_bad_archive(tmp_path: Path) -> None:
    bad = tmp_path / "bad.deb"
    bad.write_bytes(b"nope")
    with pytest.raises(ValueError, match="Bad ar magic"):
        _deb.verify_deb(bad)
