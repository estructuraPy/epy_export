"""The command line and bundled-manual plumbing the editor apps share.

``epy_reports``, ``epy_slides`` and ``epy_papers`` each registered a file
association, unregistered it, forced UTF-8 on their streams, dispatched the
parsed arguments and resolved the image placeholders of a bundled manual by
the same code. One copy lives here; the application passes what is its own
(its association, its entry points, its resource package) as arguments.
"""

from __future__ import annotations

import argparse
import contextlib
import importlib.resources
import sys
from collections.abc import Callable, Mapping
from pathlib import Path

from epy_export._core._runtimes import _winreg_assoc


def run_register(
    association: _winreg_assoc.Association, *, make_default: bool
) -> int:
    """Register ``association`` for its document types on Windows."""
    try:
        changes = _winreg_assoc.register(
            association, make_default=make_default
        )
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    for line in changes:
        print(line)
    kinds = " / ".join(association.extensions)
    print(
        f"\nDone. You can right-click a {kinds} file > Open with > "
        f"{association.app_name}."
    )
    if make_default:
        print(
            "\nWindows 10/11 will NOT honour a default app set from\n"
            "the registry alone — it requires you to confirm the\n"
            "choice in Settings (the UserChoice key is hash-signed\n"
            "and only Windows itself can produce a valid hash).\n"
            f"\nOpening Settings → Default apps for {association.app_name}.\n"
            f"Pick each extension ({', '.join(association.extensions)}) and "
            "select\n"
            f"{association.app_name} from the list."
        )
        _winreg_assoc.open_default_apps_settings(association)
    return 0


def run_unregister(association: _winreg_assoc.Association) -> int:
    """Remove the file-association keys created by ``--register``."""
    try:
        changes = _winreg_assoc.unregister(association)
    except RuntimeError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    if not changes:
        print("Nothing to remove.")
        return 0
    for line in changes:
        print(line)
    return 0


def ensure_utf8_streams() -> None:
    """Force stdout/stderr to UTF-8 so non-ASCII help text works.

    PowerShell pipes default to cp1252 on Windows, which makes argparse
    crash when ``--help`` contains characters like ``->`` arrows or
    em-dashes. Reconfiguring the streams is harmless when they are
    already UTF-8 or when stdout is unavailable (frozen GUI).
    """
    for stream in (sys.stdout, sys.stderr):
        if stream is None:
            continue
        reconfigure = getattr(stream, "reconfigure", None)
        if reconfigure is None:
            continue
        with contextlib.suppress(ValueError, OSError):
            reconfigure(encoding="utf-8", errors="replace")


def dispatch(
    argv: list[str] | None,
    *,
    parser: argparse.ArgumentParser,
    register: Callable[[bool], int],
    unregister: Callable[[], int],
    set_default: Callable[[], int],
    gui: Callable[[list[str]], int],
) -> int:
    """Parse ``argv`` and run the entry point the flags select."""
    ensure_utf8_streams()
    args = parser.parse_args(argv)
    if args.unregister:
        return unregister()
    if args.register:
        return register(args.as_default)
    if args.set_default:
        return set_default()
    return gui(args.files)


def load_manual_text(
    package: str,
    filename: str,
    images: Mapping[str, tuple[bool, str]],
) -> str:
    """Load a bundled manual and resolve its image placeholders.

    The manual ships as Markdown under ``<package>/_config/_templates/`` so
    it can be edited freely. Each placeholder in ``images`` is replaced with
    the ``file://`` URI of a bundled image so it renders even though the tab
    has no file path. ``images`` maps a placeholder to ``(is_shot, name)``;
    a screenshot (``is_shot``) resolves to its ``*_es`` twin for the Spanish
    manual (``*_es``).

    Raises:
        FileNotFoundError: the manual or one of its images is not bundled;
            the message names the missing file. A manual with a hole in it
            is a broken install, never a document to show.
    """
    text = (
        importlib.resources.files(f"{package}._config._templates")
        .joinpath(filename)
        .read_text(encoding="utf-8")
    )
    is_es = Path(filename).stem.endswith("_es")
    media = importlib.resources.files(f"{package}._config._media")
    for placeholder, (is_shot, name) in images.items():
        if is_es and is_shot:
            stem, _, ext = name.rpartition(".")
            name = f"{stem}_es.{ext}"
        image = media.joinpath(name)
        if not image.is_file():
            raise FileNotFoundError(
                f"manual {filename} needs the bundled image {name}, which "
                f"is missing from {package}/_config/_media"
            )
        text = text.replace(placeholder, Path(str(image)).resolve().as_uri())
    return text
