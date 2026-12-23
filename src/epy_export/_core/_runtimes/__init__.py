"""Make the process safe for Qt to load, before Qt loads.

One owner for the ICU pin that lived three times -- in epy_reports,
epy_slides and epy_papers -- each with its own copy of the same
docstring, two of which said "Mirrors epy_reports._pin_system_icu".
Self-documented triplication is still triplication.

Public, not private, because it now crosses a package boundary: each
application calls it explicitly at its own import, so the ordering stays
visible where it matters. This module deliberately does NOT call it on
import -- a side effect that fires from an unrelated import is how the
ordering stops being reviewable.
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path

__all__ = ["pin_system_icu"]


def pin_system_icu() -> None:
    r"""Bind Qt's ICU imports to the Windows system ICU before Qt loads.

    PySide6 >= 6.9 links ``Qt6Core.dll`` against the unversioned Windows ICU
    (``System32\icuuc.dll``, shipped since Windows 10 1703). Conda
    environments register ``Library\bin`` as a DLL directory, and the conda
    ``icu`` package exposes its own unversioned ``icuuc.dll`` there with
    version-suffixed exports — the loader binds that copy first and every
    ``PySide6.Qt*`` import dies with ``WinError 127`` (procedure not found).
    Preloading the System32 copy by full path pins the module name so Qt
    resolves against the right ICU. No-op off Windows (Qt finds the
    platform ICU there by itself), when the system DLL is absent, or when
    ICU is already loaded. The system directory is the one Windows reports;
    none is guessed.

    Raises:
        RuntimeError: Windows reports no system directory.

    If ``PySide6.QtCore`` is already in :data:`sys.modules`, Qt has already
    loaded ICU and the pin cannot take effect; the function emits a
    :class:`RuntimeWarning` and returns, because after Qt loads there is no
    way to change the binding. Callers must import the epy package before
    any ``PySide6`` import so the pin runs first.
    """
    if "PySide6.QtCore" in sys.modules:
        warnings.warn(
            "pin_system_icu() ran after Qt was already imported, the pin has "
            "no effect once Qt has loaded, and the caller should import the "
            "epy package before any PySide6 import.",
            RuntimeWarning,
            stacklevel=2,
        )
        return
    if sys.platform != "win32":
        return
    import ctypes  # noqa: PLC0415

    system_icu = _system_directory() / "icuuc.dll"
    if not system_icu.is_file():
        return
    try:
        ctypes.WinDLL(str(system_icu))
    except OSError:
        return


def _system_directory() -> Path:
    """Return the Windows system directory as Windows reports it.

    Asked of ``GetSystemDirectoryW`` rather than read from an environment
    variable with a drive-letter default, so no path is guessed.

    Raises:
        RuntimeError: The call reports no directory.
    """
    import ctypes  # noqa: PLC0415

    buffer = ctypes.create_unicode_buffer(32768)
    length = ctypes.WinDLL("kernel32").GetSystemDirectoryW(buffer, len(buffer))
    if not length:
        raise RuntimeError(
            "pin_system_icu: Windows reports no system directory "
            "(GetSystemDirectoryW returned 0), so the system ICU cannot be "
            "found."
        )
    return Path(buffer.value)
