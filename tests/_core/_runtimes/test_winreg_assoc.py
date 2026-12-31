"""File association: keys written, removed and read on a fake registry."""

from __future__ import annotations

import os
import shutil
import sys
from pathlib import Path
from types import TracebackType

import pytest

from epy_export._core._runtimes import _winreg_assoc as wa

ROOT = object()
DOC = "doc.exe"


class FakeKey:
    def __init__(self, path: str) -> None:
        self.path = path

    def __enter__(self) -> FakeKey:
        return self

    def __exit__(
        self,
        kind: type[BaseException] | None,
        value: BaseException | None,
        trace: TracebackType | None,
    ) -> None:
        return None


class FakeWinreg:
    """The slice of ``winreg`` the module uses, over a dict."""

    HKEY_CURRENT_USER = ROOT
    REG_SZ = 1
    REG_NONE = 0
    KEY_SET_VALUE = 2
    KEY_QUERY_VALUE = 1

    def __init__(self) -> None:
        self.keys: dict[str, dict[str, tuple[object, int]]] = {}
        self.open_error: type[OSError] | None = None

    def CreateKey(self, root: object, path: str) -> FakeKey:  # noqa: N802
        parts = path.split("\\")
        for end in range(1, len(parts) + 1):
            self.keys.setdefault("\\".join(parts[:end]), {})
        return FakeKey(path)

    def OpenKey(  # noqa: N802
        self, root: object, path: str, reserved: int = 0, access: int = 0
    ) -> FakeKey:
        if self.open_error is not None:
            raise self.open_error
        if path not in self.keys:
            raise FileNotFoundError(path)
        return FakeKey(path)

    def SetValueEx(  # noqa: N802
        self, key: FakeKey, name: str, reserved: int, kind: int, value: object
    ) -> None:
        self.keys[key.path][name] = (value, kind)

    def QueryValueEx(self, key: FakeKey, name: str) -> tuple[object, int]:  # noqa: N802
        values = self.keys[key.path]
        if name not in values:
            raise FileNotFoundError(name)
        return values[name]

    def DeleteValue(self, key: FakeKey, name: str) -> None:  # noqa: N802
        if name not in self.keys[key.path]:
            raise FileNotFoundError(name)
        del self.keys[key.path][name]

    def EnumKey(self, key: FakeKey, index: int) -> str:  # noqa: N802
        prefix = key.path + "\\"
        kids = sorted(
            {
                path[len(prefix) :].split("\\")[0]
                for path in self.keys
                if path.startswith(prefix)
            }
        )
        if index >= len(kids):
            raise OSError("no more")
        return kids[index]

    def DeleteKey(self, root: object, path: str) -> None:  # noqa: N802
        del self.keys[path]


@pytest.fixture
def reg(monkeypatch: pytest.MonkeyPatch) -> FakeWinreg:
    fake = FakeWinreg()
    monkeypatch.setitem(sys.modules, "winreg", fake)
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(sys, "frozen", False, raising=False)
    # The real ``which`` follows the faked platform into Windows-only calls.
    monkeypatch.setattr(shutil, "which", lambda name: None)
    return fake


def _assoc(launch_module: str | None = "pkg.app") -> wa.Association:
    return wa.Association(
        app_name="epy_demo",
        display_name="ePy Demo",
        description="Demo editor.",
        extensions=(".md", ".qmd"),
        ext_description="Demo Document",
        launch_module=launch_module,
    )


def _value(reg: FakeWinreg, path: str, name: str = "") -> object:
    return reg.keys[path][name][0]


def test_association_derives_progid_and_application_key() -> None:
    assoc = _assoc()
    assert assoc.progid == "epy_demo.Document.1"
    assert assoc.app_key == "Applications\\epy_demo.exe"


def test_register_writes_every_key_with_a_console_script(
    reg: FakeWinreg, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(shutil, "which", lambda name: f"C:\\bin\\{name}.exe")

    changes = wa.register(_assoc())

    app = "Software\\Classes\\Applications\\epy_demo.exe"
    command = '"C:\\bin\\epy_demo.exe" "%1"'
    assert _value(reg, app, "FriendlyAppName") == "ePy Demo"
    assert _value(reg, app, "ApplicationDescription") == "Demo editor."
    assert _value(reg, f"{app}\\shell\\open\\command") == command
    assert _value(reg, f"{app}\\DefaultIcon") == '"C:\\bin\\epy_demo.exe",0'
    assert reg.keys[f"{app}\\SupportedTypes"] == {
        ".md": ("", 1),
        ".qmd": ("", 1),
    }
    progid = "Software\\Classes\\epy_demo.Document.1"
    assert _value(reg, progid) == "Demo Document"
    assert _value(reg, progid, "FriendlyTypeName") == "Demo Document"
    assert _value(reg, f"{progid}\\shell\\open\\command") == command
    caps = "Software\\epy_demo\\Capabilities"
    assert _value(reg, caps, "ApplicationIcon") == (
        '"C:\\bin\\epy_demo.exe",0'
    )
    assert _value(reg, f"{caps}\\FileAssociations", ".md") == (
        "epy_demo.Document.1"
    )
    assert _value(reg, "Software\\RegisteredApplications", "epy_demo") == caps
    owp = reg.keys["Software\\Classes\\.md\\OpenWithProgids"]
    assert owp == {"epy_demo.Document.1": (b"", 0)}
    assert "" not in reg.keys["Software\\Classes\\.md"]
    assert changes[0].startswith("Registered application:")
    assert len(changes) == 3 + 2


def test_register_without_a_console_script_runs_the_module(
    reg: FakeWinreg, monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    python = tmp_path / "py" / "python.exe"
    monkeypatch.setattr(shutil, "which", lambda name: None)
    monkeypatch.setattr(sys, "executable", str(python))

    wa.register(_assoc())

    app = "Software\\Classes\\Applications\\epy_demo.exe"
    assert _value(reg, f"{app}\\shell\\open\\command") == (
        f'"{python}" -m pkg.app "%1"'
    )
    pythonw = python.with_name("pythonw.exe")
    assert _value(reg, f"{app}\\DefaultIcon") == f'"{pythonw}",0'


def test_register_frozen_or_launcherless_uses_the_running_executable(
    reg: FakeWinreg, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "executable", "C:\\app\\demo.exe")
    app = "Software\\Classes\\Applications\\epy_demo.exe"

    wa.register(_assoc(launch_module=None))
    assert _value(reg, f"{app}\\shell\\open\\command") == (
        '"C:\\app\\demo.exe" "%1"'
    )
    assert _value(reg, f"{app}\\DefaultIcon") == '"C:\\app\\demo.exe",0'

    reg.keys.clear()
    monkeypatch.setattr(sys, "frozen", True, raising=False)
    wa.register(_assoc())
    assert _value(reg, f"{app}\\shell\\open\\command") == (
        '"C:\\app\\demo.exe" "%1"'
    )


def test_make_default_writes_the_legacy_default(reg: FakeWinreg) -> None:
    changes = wa.register(_assoc(), make_default=True)

    assert _value(reg, "Software\\Classes\\.md") == "epy_demo.Document.1"
    assert _value(reg, "Software\\Classes\\.qmd") == "epy_demo.Document.1"
    assert sum("legacy default" in line for line in changes) == 2


def test_other_platforms_refuse_or_answer_neutrally(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(sys, "platform", "linux")
    with pytest.raises(RuntimeError, match="only supported on Windows"):
        wa.register(_assoc())
    with pytest.raises(RuntimeError, match="only supported on Windows"):
        wa.unregister(_assoc())
    assert wa.is_registered(_assoc()) is True
    assert wa.open_default_apps_settings(_assoc()) is False


def test_is_registered_reads_the_stored_command(
    reg: FakeWinreg, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(sys, "executable", "C:\\app\\demo.exe")
    assoc = _assoc(launch_module=None)
    assert wa.is_registered(assoc) is False

    wa.register(assoc)
    assert wa.is_registered(assoc) is True

    command = "Software\\Classes\\epy_demo.Document.1\\shell\\open\\command"
    reg.keys[command][""] = ('"D:\\other\\demo.exe" "%1"', 1)
    assert wa.is_registered(assoc) is False

    reg.open_error = PermissionError
    assert wa.is_registered(assoc) is True


def test_unregister_removes_everything_register_wrote(
    reg: FakeWinreg,
) -> None:
    assoc = _assoc()
    wa.register(assoc, make_default=True)

    changes = wa.unregister(assoc)

    assert [p for p in reg.keys if "epy_demo" in p] == []
    assert reg.keys["Software\\RegisteredApplications"] == {}
    assert reg.keys["Software\\Classes\\.md\\OpenWithProgids"] == {}
    assert reg.keys["Software\\Classes\\.md"] == {}
    assert "Removed application key: Applications\\epy_demo.exe" in changes
    assert "Removed ProgID: epy_demo.Document.1" in changes
    assert "Removed capabilities tree: Software\\epy_demo" in changes
    assert "Removed Software\\RegisteredApplications\\epy_demo" in changes
    assert (
        "Removed epy_demo.Document.1 from OpenWithProgids for .qmd" in changes
    )
    assert "Cleared legacy default for .md" in changes


def test_unregister_on_a_clean_machine_changes_nothing(
    reg: FakeWinreg,
) -> None:
    assert wa.unregister(_assoc()) == []


def test_unregister_keeps_a_default_another_app_took(
    reg: FakeWinreg,
) -> None:
    assoc = _assoc()
    wa.register(assoc, make_default=True)
    reg.keys["Software\\Classes\\.md"][""] = ("other.Document.1", 1)

    changes = wa.unregister(assoc)

    assert _value(reg, "Software\\Classes\\.md") == "other.Document.1"
    assert "Cleared legacy default for .md" not in changes
    assert "Cleared legacy default for .qmd" in changes


def test_unregister_tolerates_an_unreadable_extension_key(
    reg: FakeWinreg,
) -> None:
    assoc = _assoc()
    wa.register(assoc)
    real = reg.OpenKey

    def guarded(root, path, reserved=0, access=0):
        if path == "Software\\Classes\\.md":
            raise PermissionError(path)
        return real(root, path, reserved, access)

    reg.OpenKey = guarded  # type: ignore[method-assign]
    changes = wa.unregister(assoc)
    assert not any("legacy default for .md" in line for line in changes)


def test_open_default_apps_settings_tries_the_app_page_then_the_pane(
    reg: FakeWinreg, monkeypatch: pytest.MonkeyPatch
) -> None:
    seen: list[str] = []
    monkeypatch.setattr(os, "startfile", seen.append, raising=False)
    assert wa.open_default_apps_settings(_assoc()) is True
    assert seen == [
        "ms-settings:defaultapps?registeredAppMachineKey="
        "Software\\RegisteredApplications\\epy_demo"
    ]

    attempts: list[str] = []

    def first_fails(uri: str) -> None:
        attempts.append(uri)
        if len(attempts) == 1:
            raise OSError(uri)

    monkeypatch.setattr(os, "startfile", first_fails, raising=False)
    assert wa.open_default_apps_settings(_assoc()) is True
    assert attempts[-1] == "ms-settings:defaultapps"

    def always_fails(uri: str) -> None:
        raise OSError(uri)

    monkeypatch.setattr(os, "startfile", always_fails, raising=False)
    assert wa.open_default_apps_settings(_assoc()) is False
