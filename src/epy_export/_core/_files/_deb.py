"""Write a Debian package: the ``ar`` container and the ``tar`` members.

A ``.deb`` is an ``ar`` archive of ``debian-binary``, ``control.tar.gz``
and ``data.tar.gz``. The writers here are stdlib-only, so a package can be
built on any machine, and are shared by every application's build script.
"""

from __future__ import annotations

import io
import tarfile
from collections.abc import Sequence
from pathlib import Path

__all__ = [
    "AR_MAGIC",
    "ar_header",
    "ar_pad",
    "describe_deb",
    "tar_add_data",
    "tar_add_dir",
    "tar_add_tree",
    "verify_deb",
    "write_ar",
]

AR_MAGIC = b"!<arch>\n"
AR_HEADER_SIZE = 60


def ar_header(name: str, size: int, mode: int = 0o100644) -> bytes:
    """Build one 60-byte ar member header."""
    # Field widths: name(16) mtime(12) uid(6) gid(6) mode(8) size(10) fmag(2)
    header = (
        f"{name:<16}"  # file identifier, space-padded to 16
        f"0           "  # mtime (12 chars)
        f"0     "  # uid (6)
        f"0     "  # gid (6)
        f"{mode:<8o}"  # mode octal (8)
        f"{size:<10}"  # size decimal (10)
        "\x60\n"  # fmag (2)
    )
    encoded = header.encode("ascii")
    if len(encoded) != AR_HEADER_SIZE:
        raise ValueError(f"ar header wrong length: {len(encoded)}")
    return encoded


def ar_pad(data: bytes) -> bytes:
    """Pad data to an even byte boundary (ar requires this)."""
    if len(data) % 2 == 1:
        return data + b"\n"
    return data


def write_ar(path: Path, members: Sequence[tuple[str, bytes]]) -> None:
    """Write an ar archive to path with the given (name, data) members."""
    with path.open("wb") as fh:
        fh.write(AR_MAGIC)
        for name, data in members:
            fh.write(ar_header(name, len(data)))
            fh.write(ar_pad(data))


def describe_deb(path: Path) -> list[tuple[str, int]]:
    """Read the ar archive back and return its (member name, size) pairs.

    Raises:
        ValueError: The magic is wrong or a header is truncated.
    """
    members: list[tuple[str, int]] = []
    with path.open("rb") as fh:
        magic = fh.read(len(AR_MAGIC))
        if magic != AR_MAGIC:
            raise ValueError(f"Bad ar magic: {magic!r}")
        while header := fh.read(AR_HEADER_SIZE):
            if len(header) < AR_HEADER_SIZE:
                raise ValueError("Truncated ar header")
            name = header[0:16].decode("ascii").rstrip()
            size = int(header[48:58].decode("ascii").strip())
            members.append((name, size))
            fh.read(size + (size % 2))  # skip content and its padding
    return members


def verify_deb(path: Path) -> str:
    """Return a printable report of the members of the ar archive at ``path``.

    Raises:
        ValueError: The magic is wrong or a header is truncated.
    """
    lines = [f"\nVerification \u2014 ar members in {path.name}:"]
    lines.extend(
        f"  {name:<20} {size:>10,} bytes" for name, size in describe_deb(path)
    )
    lines.append("  (structure OK)")
    return "\n".join(lines)


def tar_add_data(
    tf: tarfile.TarFile,
    arcname: str,
    data: bytes,
    mode: int = 0o644,
) -> None:
    """Add raw bytes as a file entry in a TarFile."""
    info = tarfile.TarInfo(name=arcname)
    info.size = len(data)
    info.mode = mode
    tf.addfile(info, io.BytesIO(data))


def tar_add_dir(tf: tarfile.TarFile, arcname: str, mode: int = 0o755) -> None:
    """Add a directory entry in a TarFile."""
    info = tarfile.TarInfo(name=arcname)
    info.type = tarfile.DIRTYPE
    info.mode = mode
    tf.addfile(info)


def tar_add_tree(
    tf: tarfile.TarFile,
    src_dir: Path,
    dst_prefix: str,
    skip: Path,
) -> None:
    """Recursively add all files from ``src_dir`` into ``dst_prefix``/.

    ``__pycache__`` folders and ``.pyc`` files are never shipped. ``skip``
    is the application's build-tooling folder (its ``_packaging``, with
    its gitignored ``dist/`` output): it lives inside the package tree and
    must not be installed with it, the same rule as the wheel's exclude.
    """
    for path in sorted(src_dir.rglob("*")):
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        if path == skip or skip in path.parents:
            continue
        rel = path.relative_to(src_dir)
        arcname = f"{dst_prefix}/{rel}".replace("\\", "/")
        if path.is_dir():
            tar_add_dir(tf, arcname)
        else:
            tar_add_data(tf, arcname, path.read_bytes())
