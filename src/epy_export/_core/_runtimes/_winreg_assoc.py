r"""Windows file-association helpers shared by the document apps (HKCU only).

One implementation serves every app: an :class:`Association` names the app,
its extensions and how it is launched, and the four verbs take it.

* :func:`register` advertises the app in HKCU so it appears under "Open
  with..." and in *Settings > Default apps*. With ``make_default=True``
  it also writes the legacy default handler. Since Windows 8 the real
  default is gated by a per-user ``UserChoice`` key signed with a hash only
  Windows can produce, so no third-party app can set it silently; the user
  confirms in Settings (see :func:`open_default_apps_settings`).
* :func:`unregister` removes every key :func:`register` wrote, and the
  legacy default only while it still names this app's ProgID.
* :func:`is_registered` tells whether the stored open command is the
  running executable.

All keys live under ``HKEY_CURRENT_USER`` (``Software\Classes``,
``Software\<app>`` and ``Software\RegisteredApplications``). ``winreg`` is
imported inside the functions so the module imports on any platform.
"""

from __future__ import annotations

import os
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path

__all__ = [
    "Association",
    "is_registered",
    "open_default_apps_settings",
    "register",
    "unregister",
]

_PLATFORM_ERROR = "File association is only supported on Windows."
_SETTINGS_URI = "ms-settings:defaultapps"


@dataclass(frozen=True)
class Association:
    """What one app registers for its documents.

    Attributes:
        app_name: Registry-safe app name, also the console-script name.
        display_name: The name Windows shows for the app.
        description: One-line description shown by the "Open with" picker.
        extensions: The extensions handled, each with its leading dot.
        ext_description: The document type's friendly name.
        launch_module: Module run with ``python -m`` when no console
            script is installed. ``None`` means the running executable is
            itself the launcher (a frozen selector such as epy_studio).
    """

    app_name: str
    display_name: str
    description: str
    extensions: tuple[str, ...]
    ext_description: str
    launch_module: str | None

    @property
    def progid(self) -> str:
        """The ProgID the document types are bound to."""
        return f"{self.app_name}.Document.1"

    @property
    def app_key(self) -> str:
        """The ``Applications`` key shown by the "Open with" picker."""
        return f"Applications\\{self.app_name}.exe"


def _require_windows() -> None:
    if sys.platform != "win32":
        raise RuntimeError(_PLATFORM_ERROR)


def _is_frozen() -> bool:
    return bool(getattr(sys, "frozen", False))


def _open_command(assoc: Association) -> str:
    """Build the shell ``open`` command string for the registry."""
    if assoc.launch_module is None or _is_frozen():
        return f'"{sys.executable}" "%1"'
    exe = shutil.which(assoc.app_name)
    if exe:
        return f'"{exe}" "%1"'
    return f'"{sys.executable}" -m {assoc.launch_module} "%1"'


def _icon_source(assoc: Association) -> str:
    """Return a ``"path",index`` icon source for the registry."""
    if assoc.launch_module is None or _is_frozen():
        return f'"{sys.executable}",0'
    exe = shutil.which(assoc.app_name)
    if exe:
        return f'"{exe}",0'
    return f'"{Path(sys.executable).with_name("pythonw.exe")}",0'


def _put(path: str, values: dict[str, str]) -> None:
    """Create ``path`` under HKCU and write each ``name: value`` string."""
    import winreg

    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, path) as key:
        for name, value in values.items():
            winreg.SetValueEx(key, name, 0, winreg.REG_SZ, value)


def is_registered(assoc: Association) -> bool:
    """Return whether the stored open command is this executable.

    A missing key means nothing ever registered. A key naming a different
    executable means another install owns the association. Any other
    registry error answers ``True``: a machine whose policy blocks HKCU
    must not be asked the same question on every start. Off Windows the
    answer is ``True`` too, because there is nothing to register.

    Args:
        assoc: The app's association.

    Returns:
        ``True`` when registered to this executable or unreadable.
    """
    if sys.platform != "win32":
        return True
    import winreg

    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER,
            f"Software\\Classes\\{assoc.progid}\\shell\\open\\command",
        ) as key:
            stored, _ = winreg.QueryValueEx(key, "")
    except FileNotFoundError:
        return False
    except OSError:
        return True
    return str(stored).strip().lower() == _open_command(assoc).lower()


def register(assoc: Association, make_default: bool = False) -> list[str]:
    """Register the app for its extensions in HKCU.

    Args:
        assoc: The app's association.
        make_default: Also write the legacy default handler. Windows 10/11
            only honours it after the user confirms in Settings.

    Returns:
        Human-readable lines describing what was changed.

    Raises:
        RuntimeError: On a non-Windows platform.
    """
    _require_windows()
    import winreg

    cmd = _open_command(assoc)
    icon = _icon_source(assoc)
    progid = assoc.progid
    changes: list[str] = []

    app_root = f"Software\\Classes\\{assoc.app_key}"
    _put(
        app_root,
        {
            "FriendlyAppName": assoc.display_name,
            "ApplicationName": assoc.display_name,
            "ApplicationDescription": assoc.description,
        },
    )
    _put(f"{app_root}\\DefaultIcon", {"": icon})
    _put(f"{app_root}\\shell\\open\\command", {"": cmd})
    _put(f"{app_root}\\SupportedTypes", dict.fromkeys(assoc.extensions, ""))
    changes.append(f"Registered application: {app_root}")

    progid_root = f"Software\\Classes\\{progid}"
    _put(
        progid_root,
        {"": assoc.ext_description, "FriendlyTypeName": assoc.ext_description},
    )
    _put(f"{progid_root}\\DefaultIcon", {"": icon})
    _put(f"{progid_root}\\shell\\open\\command", {"": cmd})
    changes.append(f"Registered ProgID: {progid_root}")

    caps_root = f"Software\\{assoc.app_name}\\Capabilities"
    _put(
        caps_root,
        {
            "ApplicationName": assoc.display_name,
            "ApplicationDescription": assoc.description,
            "ApplicationIcon": icon,
        },
    )
    _put(
        f"{caps_root}\\FileAssociations",
        dict.fromkeys(assoc.extensions, progid),
    )
    _put("Software\\RegisteredApplications", {assoc.app_name: caps_root})
    changes.append(f"Registered application capabilities: {caps_root}")

    for ext in assoc.extensions:
        ext_root = f"Software\\Classes\\{ext}"
        with winreg.CreateKey(
            winreg.HKEY_CURRENT_USER, f"{ext_root}\\OpenWithProgids"
        ) as key:
            winreg.SetValueEx(key, progid, 0, winreg.REG_NONE, b"")
        changes.append(f"Added {progid} to OpenWithProgids for {ext}")
        if make_default:
            _put(ext_root, {"": progid})
            changes.append(
                f"Wrote legacy default for {ext} -> {progid} "
                "(Windows may still require user confirmation)."
            )
    return changes


def open_default_apps_settings(assoc: Association) -> bool:
    """Open *Settings > Apps > Default apps* on this app's page.

    Windows 11 opens the per-app page. Where the OS cannot resolve that
    URI (Windows 10) the global *Default apps* pane is opened instead.

    Args:
        assoc: The app's association.

    Returns:
        ``True`` if a Settings URI was launched, ``False`` off Windows or
        when the OS resolved none.
    """
    if sys.platform != "win32":
        return False
    specific = (
        f"{_SETTINGS_URI}?registeredAppMachineKey="
        f"Software\\RegisteredApplications\\{assoc.app_name}"
    )
    for uri in (specific, _SETTINGS_URI):
        try:
            os.startfile(uri)
        except OSError:
            continue
        return True
    return False


def _delete_tree(root: int, path: str) -> bool:
    """Recursively delete a registry key; return whether it existed."""
    import winreg

    try:
        with winreg.OpenKey(root, path) as key:
            while True:
                try:
                    sub = winreg.EnumKey(key, 0)
                except OSError:
                    break
                _delete_tree(root, f"{path}\\{sub}")
        winreg.DeleteKey(root, path)
    except FileNotFoundError:
        return False
    return True


def _delete_value(root: int, path: str, name: str) -> bool:
    """Delete one value of a key; return whether it existed."""
    import winreg

    try:
        with winreg.OpenKey(root, path, 0, winreg.KEY_SET_VALUE) as key:
            winreg.DeleteValue(key, name)
    except FileNotFoundError:
        return False
    return True


def _clear_legacy_default(root: int, ext_root: str, progid: str) -> bool:
    """Delete the extension's default value only while it names ``progid``.

    Another application may have taken the default since; removing someone
    else's association is a worse bug than leaving ours behind.
    """
    import winreg

    try:
        with winreg.OpenKey(
            root,
            ext_root,
            0,
            winreg.KEY_SET_VALUE | winreg.KEY_QUERY_VALUE,
        ) as key:
            current, _kind = winreg.QueryValueEx(key, "")
            if current != progid:
                return False
            winreg.DeleteValue(key, "")
    except OSError:
        return False
    return True


def unregister(assoc: Association) -> list[str]:
    """Remove every key :func:`register` wrote.

    Args:
        assoc: The app's association.

    Returns:
        Human-readable lines describing what was removed.

    Raises:
        RuntimeError: On a non-Windows platform.
    """
    _require_windows()
    import winreg

    root = winreg.HKEY_CURRENT_USER
    progid = assoc.progid
    changes: list[str] = []
    if _delete_tree(root, f"Software\\Classes\\{assoc.app_key}"):
        changes.append(f"Removed application key: {assoc.app_key}")
    if _delete_tree(root, f"Software\\Classes\\{progid}"):
        changes.append(f"Removed ProgID: {progid}")
    if _delete_tree(root, f"Software\\{assoc.app_name}"):
        changes.append(
            f"Removed capabilities tree: Software\\{assoc.app_name}"
        )
    # The RegisteredApplications key itself is shared: drop only our value.
    if _delete_value(root, "Software\\RegisteredApplications", assoc.app_name):
        changes.append(
            f"Removed Software\\RegisteredApplications\\{assoc.app_name}"
        )
    for ext in assoc.extensions:
        ext_root = f"Software\\Classes\\{ext}"
        if _delete_value(root, f"{ext_root}\\OpenWithProgids", progid):
            changes.append(f"Removed {progid} from OpenWithProgids for {ext}")
        if _clear_legacy_default(root, ext_root, progid):
            changes.append(f"Cleared legacy default for {ext}")
    return changes
