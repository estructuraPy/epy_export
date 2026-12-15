"""Named configuration templates (presets) persisted as JSON files.

A template bundles a document's appearance settings (the visual theme, the
page format laid over it and the front-matter keys ``csl``, ``header``,
``footer``, ``page-numbers``, ``page-size``, ``cover`` and ``logo``) so a
house style can be captured once and re-applied to any document. Document
content such as the title, author or date is never stored.

Each template is one JSON file under the user's application config
directory, in the application's own namespace::

    <AppConfigLocation>/<app>/templates/<name>.json

The JSON is a single-line leaf object, matching the data-file house style.
Every function takes an optional ``base_dir`` so tests can use a temporary
directory. One copy here replaces the near-identical ``_templates.py`` of
epy_reports and epy_slides; the application names itself.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

__all__ = [
    "delete_template",
    "list_templates",
    "load_template",
    "save_template",
]

_SAFE_NAME_RE = re.compile(r"[^A-Za-z0-9 _-]+")
"""Characters allowed in a template name, which is used as a file stem."""


def _config_base_dir(app: str) -> Path:
    """Return ``<AppConfigLocation>/<app>/templates`` for this user."""
    from PySide6.QtCore import QStandardPaths  # noqa: PLC0415

    root = QStandardPaths.writableLocation(
        QStandardPaths.StandardLocation.AppConfigLocation
    )
    return Path(root) / app / "templates"


def _resolve_base(app: str, base_dir: Path | None) -> Path:
    return base_dir if base_dir is not None else _config_base_dir(app)


def _safe_name(name: str) -> str:
    """Strip characters outside ``[A-Za-z0-9 _-]`` and surrounding blanks."""
    return _SAFE_NAME_RE.sub("", name).strip()


def list_templates(app: str, base_dir: Path | None = None) -> list[str]:
    """Return the sorted names of ``app``'s saved templates."""
    root = _resolve_base(app, base_dir)
    if not root.is_dir():
        return []
    return sorted(p.stem for p in root.glob("*.json"))


def load_template(
    app: str, name: str, base_dir: Path | None = None
) -> dict:
    """Load a saved template by name.

    Raises:
        FileNotFoundError: When no template with that name exists.
    """
    path = _resolve_base(app, base_dir) / f"{_safe_name(name)}.json"
    if not path.is_file():
        raise FileNotFoundError(f"No template named {name!r}")
    return json.loads(path.read_text(encoding="utf-8"))


def save_template(
    app: str, name: str, data: dict, base_dir: Path | None = None
) -> None:
    """Persist ``data`` as a named template.

    Raises:
        ValueError: When ``name`` sanitizes to an empty string.
    """
    safe = _safe_name(name)
    if not safe:
        raise ValueError("Template name must contain a usable character")
    root = _resolve_base(app, base_dir)
    root.mkdir(parents=True, exist_ok=True)
    payload = json.dumps(data, ensure_ascii=False, separators=(", ", ": "))
    (root / f"{safe}.json").write_text(payload, encoding="utf-8")


def delete_template(
    app: str, name: str, base_dir: Path | None = None
) -> None:
    """Delete a saved template; nothing happens when it does not exist."""
    path = _resolve_base(app, base_dir) / f"{_safe_name(name)}.json"
    path.unlink(missing_ok=True)
