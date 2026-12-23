"""The ICU pin, and the one thing it could not say before.

``pin_system_icu()`` has to run BEFORE Qt loads: Qt resolves ICU at load
time, and on a conda machine the loader binds a copy whose exports do
not match. Get the order wrong and every ``PySide6.Qt*`` import dies
with a raw Windows DLL error that names nothing -- not the pin, not the
ordering, not the package that should have been imported first.

Two shipped example scripts got that order wrong and failed exactly
that way. The scripts are fixed; this is about the pin being able to
SAY so when it happens again somewhere nobody has looked yet.
"""

from __future__ import annotations

import sys
import warnings
from pathlib import Path
from typing import Any

import pytest

from epy_export._core._runtimes import pin_system_icu


def test_pinning_after_qt_is_already_loaded_says_so(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The whole point. Without this warning the next script that gets
    # the order wrong reports "DLL load failed" and the person has no
    # thread to pull: the message names no module, no package and no
    # ordering rule.
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", object())
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pin_system_icu()
    assert len(caught) == 1
    assert issubclass(caught[0].category, RuntimeWarning)
    said = str(caught[0].message)
    assert "PySide6" in said
    assert "import" in said


def test_pinning_before_qt_loads_is_silent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # The control. A pin that warned unconditionally would satisfy the
    # test above while making every correct program noisy -- and a
    # warning every correct program prints is a warning nobody reads.
    monkeypatch.delitem(sys.modules, "PySide6.QtCore", raising=False)
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        pin_system_icu()
    assert not caught


def test_the_warning_does_not_raise(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # A process that already imported Qt successfully -- off conda, or
    # where the system ICU won anyway -- must keep working. The warning
    # is for the run that is about to fail mysteriously, not a refusal
    # of the run that is fine.
    monkeypatch.setitem(sys.modules, "PySide6.QtCore", object())
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        pin_system_icu()


def test_pinning_is_a_noop_off_windows(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from epy_export._core import _runtimes as _runtime

    monkeypatch.delitem(sys.modules, "PySide6.QtCore", raising=False)
    monkeypatch.setattr(_runtime.sys, "platform", "linux")
    pin_system_icu()  # must not raise


def test_pinning_is_a_noop_when_the_system_dll_is_absent(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from epy_export._core import _runtimes as _runtime

    monkeypatch.delitem(sys.modules, "PySide6.QtCore", raising=False)
    monkeypatch.setattr(_runtime.sys, "platform", "win32")
    monkeypatch.setattr(_runtime, "_system_directory", lambda: Path("sys32"))
    monkeypatch.setattr(_runtime.Path, "is_file", lambda self: False)
    pin_system_icu()  # must not raise


def test_pinning_is_a_noop_when_the_preload_itself_fails(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import ctypes

    from epy_export._core import _runtimes as _runtime

    def _raise(*_args: object, **_kwargs: object) -> None:
        raise OSError("preload failed")

    monkeypatch.delitem(sys.modules, "PySide6.QtCore", raising=False)
    monkeypatch.setattr(_runtime.sys, "platform", "win32")
    monkeypatch.setattr(_runtime, "_system_directory", lambda: Path("sys32"))
    monkeypatch.setattr(_runtime.Path, "is_file", lambda self: True)
    monkeypatch.setattr(ctypes, "WinDLL", _raise, raising=False)
    pin_system_icu()  # must not raise


class _Kernel32:
    """Stands in for ``kernel32``: writes ``answer`` and returns its length."""

    def __init__(self, answer: str) -> None:
        self.answer = answer

    def GetSystemDirectoryW(self, buffer: Any, size: int) -> int:  # noqa: N802
        assert size > len(self.answer)
        buffer.value = self.answer
        return len(self.answer)


def test_the_system_directory_is_the_one_windows_reports(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import ctypes

    from epy_export._core import _runtimes as _runtime

    answer = str(Path("os_root") / "System32")
    monkeypatch.setattr(
        ctypes, "WinDLL", lambda name: _Kernel32(answer), raising=False
    )
    assert _runtime._system_directory() == Path(answer)


def test_no_reported_system_directory_is_refused_by_name(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import ctypes

    from epy_export._core import _runtimes as _runtime

    monkeypatch.setattr(
        ctypes, "WinDLL", lambda name: _Kernel32(""), raising=False
    )
    with pytest.raises(RuntimeError, match="no system directory"):
        _runtime._system_directory()


def test_the_pin_preloads_the_icu_of_the_reported_directory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import ctypes

    from epy_export._core import _runtimes as _runtime

    loaded: list[str] = []
    monkeypatch.delitem(sys.modules, "PySide6.QtCore", raising=False)
    monkeypatch.setattr(_runtime.sys, "platform", "win32")
    monkeypatch.setattr(_runtime, "_system_directory", lambda: Path("sys32"))
    monkeypatch.setattr(_runtime.Path, "is_file", lambda self: True)
    monkeypatch.setattr(ctypes, "WinDLL", loaded.append, raising=False)
    pin_system_icu()
    assert loaded == [str(Path("sys32") / "icuuc.dll")]
