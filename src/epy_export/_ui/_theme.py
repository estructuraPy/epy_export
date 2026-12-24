"""One palette and one stylesheet for the whole family.

The default Qt style on Windows is the one shipped with the operating
system, and it is the reason every ePy window looked like a program from
2001. This module does not restyle each widget by hand: it builds ONE
stylesheet from a small palette and hands it to ``QApplication``, so a
window and every dialog it opens share the same surface, accent and
spacing.

The palettes are named after the document layouts the suite already
standardises (``corporate``, ``academic``, ``classic``, ``minimal``,
``technical``), so choosing a look is choosing one of the names a reader
already meets in epy_docs. Nothing here imports Qt: :func:`apply` takes
any object with ``setStyleSheet``, which keeps this module safe to import
from a package that never draws anything.
"""

from __future__ import annotations

import contextlib
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

from epy_export._core._styles._appearance import CustomTile
from epy_export._core._styles._door import layout_display_name, list_layout_ids
from epy_export._core._styles._identity_css import identity_css
from epy_export._ui import _theme_style
from epy_export._ui._theme_style import ThemeError, UserTheme

__all__ = [
    "DEFAULT_THEME",
    "PALETTES",
    "apply",
    "apply_chrome",
    "THEME_SUFFIXES",
    "ThemeError",
    "UserTheme",
    "bundled_names",
    "delete_user_theme",
    "display_name",
    "ensure_deletable",
    "is_user_theme",
    "names",
    "palette",
    "qss",
    "read_theme_file",
    "read_user_theme",
    "reload_user_themes",
    "theme_css",
    "theme_palette",
    "save_user_theme",
    "user_theme_ids",
    "chrome_theme_tiles",
    "theme_display_name",
    "theme_tile",
    "user_theme_tiles",
    "user_themes_dir",
    "namespace",
    "use_namespace",
    "document_layout",
    "validate_palette",
]

Theme = dict[str, str]

TILE_CHIPS = ("primary", "accent", "surface")
"""The palette keys a custom theme's tile shows as colour chips."""

PALETTES: dict[str, Theme] = {
    "corporate": {
        "primary": "#00217e",
        "accent": "#0b5cff",
        "surface": "#ffffff",
        "surface_alt": "#f4f6fb",
        "text": "#111827",
        "muted": "#5f636f",
        "border": "#d5daea",
        "on_primary": "#ffffff",
    },
    "academic": {
        "primary": "#1f4e5f",
        "accent": "#2a9d8f",
        "surface": "#ffffff",
        "surface_alt": "#eef5f4",
        "text": "#132a30",
        "muted": "#55707a",
        "border": "#cfe0dd",
        "on_primary": "#ffffff",
    },
    "classic": {
        "primary": "#6b4f2a",
        "accent": "#a4713b",
        "surface": "#fffdf8",
        "surface_alt": "#f6efe3",
        "text": "#2b2014",
        "muted": "#7a6a55",
        "border": "#e3d6c2",
        "on_primary": "#ffffff",
    },
    "minimal": {
        "primary": "#222222",
        "accent": "#4a4a4a",
        "surface": "#ffffff",
        "surface_alt": "#f3f3f3",
        "text": "#191919",
        "muted": "#6b6b6b",
        "border": "#dedede",
        "on_primary": "#ffffff",
    },
    "technical": {
        "primary": "#0f3d3e",
        "accent": "#00a8a8",
        "surface": "#ffffff",
        "surface_alt": "#eef6f6",
        "text": "#0d2425",
        "muted": "#4f6b6c",
        "border": "#c9dede",
        "on_primary": "#ffffff",
    },
    "craft": {
        # ArtCraft's brand teal, cyan and a cool paper surface. The
        # document layouts keep their own colours; this palette paints
        # only the application chrome around them.
        "primary": "#0b6f88",
        "accent": "#14a3c7",
        "surface": "#ffffff",
        "surface_alt": "#eef7fa",
        "text": "#0b1b2a",
        "muted": "#4b6472",
        "border": "#9fbac6",
        "on_primary": "#ffffff",
    },
    "handwritten": {
        "primary": "#464646",
        "accent": "#696969",
        "surface": "#f0f0f0",
        "surface_alt": "#ebe6d7",
        "text": "#323232",
        "muted": "#5a5a5a",
        "border": "#a9a9a9",
        "on_primary": "#ffffff",
    },
    "creative": {
        "primary": "#6d28d9",
        "accent": "#f59e0b",
        "surface": "#fffdf9",
        "surface_alt": "#f5edff",
        "text": "#241b32",
        "muted": "#6b5b7a",
        "border": "#c9b6e4",
        "on_primary": "#ffffff",
    },
    "professional": {
        "primary": "#1e3a5f",
        "accent": "#2f7d8c",
        "surface": "#ffffff",
        "surface_alt": "#eef3f7",
        "text": "#14202b",
        "muted": "#536575",
        "border": "#b9c8d4",
        "on_primary": "#ffffff",
    },
    "scientific": {
        "primary": "#12355b",
        "accent": "#0f8b8d",
        "surface": "#ffffff",
        "surface_alt": "#edf5f7",
        "text": "#102a3a",
        "muted": "#526b78",
        "border": "#b8d2d8",
        "on_primary": "#ffffff",
    },
    "craft_dark": {
        "primary": "#8ed8ec",
        "accent": "#14a3c7",
        "surface": "#0d1b22",
        "surface_alt": "#122832",
        "text": "#f1f8fa",
        "muted": "#a8c0c9",
        "border": "#31515f",
        "on_primary": "#06232c",
    },
}
"""Theme name -> colour table. The names are the standard layout names."""

DEFAULT_THEME = "craft"
"""What a window uses until the reader picks another."""

PALETTE_KEYS = (
    "primary",
    "accent",
    "surface",
    "surface_alt",
    "text",
    "muted",
    "border",
    "on_primary",
)
"""Every colour a complete suite theme declares."""

USER_THEMES: dict[str, Theme] = {}
"""Custom themes loaded from the active application directory."""

_NAMESPACE = ""
"""Which application owns the active custom-theme catalogue."""


def use_namespace(namespace: str) -> None:
    """Select one application's private theme catalogue."""
    global _NAMESPACE
    _NAMESPACE = namespace.strip()
    reload_user_themes()


def namespace() -> str:
    """Return the application that owns the active catalogue."""
    return _NAMESPACE


def _safe_stem(name: str) -> str:
    """Turn a display name into a stable file stem."""
    stem = re.sub(r"[^a-zA-Z0-9._-]+", "-", name.strip().lower())
    return stem.strip("-._") or "custom-theme"


def _config_base() -> Path:
    """Return the per-user configuration root of this operating system."""
    if sys.platform == "win32":
        appdata = os.environ.get("APPDATA")
        if appdata:
            return Path(appdata)
        return Path.home() / "AppData" / "Roaming"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support"
    xdg = os.environ.get("XDG_CONFIG_HOME")
    return Path(xdg) if xdg else Path.home() / ".config"


def user_themes_dir() -> Path:
    """Return the shared user-theme directory."""
    override = os.environ.get("EPY_SUITE_THEMES_DIR", "").strip()
    if override:
        root = Path(override)
    else:
        root = _config_base() / "ePy Suite" / "themes"
    return root / _NAMESPACE if _NAMESPACE else root


def validate_palette(colors: dict[str, str]) -> dict[str, str]:
    """Return a complete palette or raise ``ValueError``."""
    clean: dict[str, str] = {}
    for key in PALETTE_KEYS:
        value = str(colors.get(key, "")).strip()
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", value):
            raise ValueError(f"invalid colour for {key}: {value!r}")
        clean[key] = value
    return clean


THEME_KEYS = frozenset(
    {
        "id",
        "display_name",
        "palette",
        "document_layout",
        "typography",
        "callouts",
    }
)
"""Every top-level key a stored theme may carry."""

THEME_SUFFIXES = (".json", ".epyson")
"""The suffixes a stored theme may carry (papers writes ``.epyson``)."""


def read_theme_file(path: Path) -> UserTheme:
    """Read one stored theme, in the suite's one shape.

    The file name stem is the theme id. The flat eight-colour ``palette``
    is required; ``typography`` and ``callouts`` are optional blocks. A
    key outside :data:`THEME_KEYS` or :data:`PALETTE_KEYS` (the old nested
    palette of ``page``/``code``/``colors``, ``font_families``,
    ``treatment``, ``layout_name``) is refused by name, never translated.

    Raises:
        ThemeError: Naming the file, when it cannot be read, is not a JSON
            object or holds an invalid value.
    """
    from epy_kepygit.epy_suite_connect import read_epyson  # noqa: PLC0415

    where = path.name
    try:
        raw = (
            read_epyson(path)
            if path.suffix == ".epyson"
            else json.loads(path.read_text(encoding="utf-8"))
        )
    except (OSError, ValueError) as error:
        raise ThemeError(
            f"{where}: cannot be read as a theme: {error}"
        ) from error
    if not isinstance(raw, dict):
        raise ThemeError(f"{where}: a theme is a JSON object")
    palette_raw = raw.get("palette")
    if not isinstance(palette_raw, dict):
        raise ThemeError(f"{where}: a theme needs a palette object")
    for key in raw:
        if key not in THEME_KEYS:
            raise ThemeError(f"{where}: unknown key {key!r}")
    for key in palette_raw:
        if key not in PALETTE_KEYS:
            raise ThemeError(f"{where}: unknown palette key {key!r}")
    try:
        colors = validate_palette(palette_raw)
    except ValueError as error:
        raise ThemeError(f"{where}: {error}") from error
    typography = (
        _theme_style.parse_typography(raw["typography"], f"{where}.typography")
        if "typography" in raw
        else None
    )
    callouts = (
        _theme_style.parse_callouts(raw["callouts"], f"{where}.callouts")
        if "callouts" in raw
        else None
    )
    name = str(raw.get("display_name") or path.stem).strip()
    layout = str(raw.get("document_layout") or "corporate").strip()
    return UserTheme(
        path.stem, name or path.stem, colors, layout, typography, callouts
    )


def _theme_files(directory: Path) -> list[Path]:
    """Return the stored theme files of ``directory``, ``.json`` first."""
    return [
        path
        for suffix in THEME_SUFFIXES
        for path in sorted(directory.glob(f"*{suffix}"))
    ]


def reload_user_themes() -> dict[str, Theme]:
    """Reload the shared custom-theme catalogue.

    A file that cannot be read is skipped, and so is a second file of an
    id already loaded (a ``.json`` wins over an ``.epyson`` of its stem).
    """
    USER_THEMES.clear()
    USER_NAMES.clear()
    USER_LAYOUTS.clear()
    USER_STYLES.clear()
    directory = user_themes_dir()
    if directory.is_dir():
        for path in _theme_files(directory):
            if path.stem in USER_STYLES:
                continue
            try:
                loaded = read_theme_file(path)
            except ThemeError:
                continue
            USER_STYLES[loaded.id] = loaded
            USER_THEMES[loaded.id] = loaded.palette
            USER_NAMES[loaded.id] = loaded.name
            USER_LAYOUTS[loaded.id] = loaded.document_layout
    return USER_THEMES


USER_STYLES: dict[str, UserTheme] = {}
"""Custom theme id -> the whole stored theme, optional blocks included."""

USER_NAMES: dict[str, str] = {}
"""Custom theme id -> display name."""

USER_LAYOUTS: dict[str, str] = {}
"""Custom theme id -> epy_docs document layout."""


def bundled_names() -> list[str]:
    """Return the bundled palette names, in catalogue order."""
    return list(PALETTES)


def document_layout(name: str) -> str:
    """Return the epy_docs layout a theme carries.

    A custom theme carries the layout it was saved with. A bundled
    palette named after a layout carries that layout. A palette that
    paints only the application chrome (``craft``, ``craft_dark``) is
    named after no layout and carries none, so it answers ``""`` and the
    document keeps the layout it already has.

    Args:
        name: A bundled or custom theme name.

    Returns:
        The layout id, or ``""`` for a chrome-only palette.

    Raises:
        ValueError: Naming the theme and what epy_docs offers, when the
            name is no theme, or its layout is not one epy_docs
            publishes. There is no layout to fall back to.
        BackendUnavailableError: When epy_docs cannot be asked.
    """
    published = list_layout_ids()
    if name in USER_LAYOUTS:
        layout = USER_LAYOUTS[name]
        if layout not in published:
            raise ValueError(
                f"theme {name!r} carries the layout {layout!r}, which "
                f"epy_docs does not publish; it offers: "
                f"{', '.join(published)}."
            )
        return layout
    if name in published:
        return name
    if name in PALETTES:
        return ""
    raise ValueError(
        f"{name!r} is neither a theme nor a layout; epy_docs offers the "
        f"layouts: {', '.join(published)}."
    )


def names() -> list[str]:
    """Return bundled and custom theme names."""
    return bundled_names() + [
        name for name in USER_THEMES if name not in PALETTES
    ]


def display_name(name: str) -> str:
    """Return the visible name of a bundled or custom theme."""
    return USER_NAMES.get(name) or name.replace("_", " ").title()


def is_user_theme(name: str) -> bool:
    """Whether ``name`` belongs to the user catalogue."""
    return name in USER_THEMES and name not in PALETTES


def user_theme_ids() -> set[str]:
    """Return the ids of the custom themes."""
    return set(USER_THEMES)


def theme_tile(name: str) -> CustomTile:
    """Return the gallery tile of any theme: custom, bundled or chrome-only.

    The tile is the epy_docs identity the theme carries with the theme's
    primary, accent and surface colours as chips; a chrome-only palette
    carries no identity (``""``) and is drawn from its chips alone.

    Raises:
        ValueError: When ``name`` is no theme (see :func:`document_layout`).
    """
    colors = palette(name)
    return CustomTile(
        name,
        display_name(name),
        document_layout(name),
        tuple(colors[key] for key in TILE_CHIPS),
    )


def user_theme_tiles() -> tuple[CustomTile, ...]:
    """Return one gallery tile per custom theme, in catalogue order."""
    return tuple(
        theme_tile(name) for name in USER_THEMES if name not in PALETTES
    )


def chrome_theme_tiles() -> tuple[CustomTile, ...]:
    """Return a tile per bundled palette that carries no epy_docs identity."""
    return tuple(
        theme_tile(name) for name in PALETTES if not document_layout(name)
    )


def theme_display_name(name: str, language: str = "es") -> str:
    """Return the visible name of a theme in ``language``.

    A custom theme keeps the name its author gave it. A bundled theme
    named after a published identity takes epy_docs' localized name; any
    other bundled theme is its title-cased id.
    """
    if name not in USER_THEMES and name in list_layout_ids():
        return layout_display_name(name, language)
    return display_name(name)


def save_user_theme(
    name: str,
    colors: dict[str, str],
    *,
    theme_id: str | None = None,
    document_layout: str = "corporate",
    typography: dict[str, Any] | None = None,
    callouts: dict[str, dict[str, str]] | None = None,
) -> str:
    """Persist one custom theme and return its id.

    Args:
        name: The display name.
        colors: The eight palette colours.
        theme_id: The id to overwrite; derived from ``name`` when omitted.
        document_layout: The epy_docs identity the theme carries.
        typography: The optional typography block (see ``_theme_style``).
        callouts: The optional callouts block.

    Raises:
        ThemeError: Naming the theme or the key, when the name is empty,
            the id is a built-in theme or a colour, size or weight is
            invalid.
    """
    try:
        palette = validate_palette(colors)
    except ValueError as error:
        raise ThemeError(str(error)) from error
    clean_name = name.strip()
    if not clean_name:
        raise ThemeError("a theme needs a display name")
    chosen = _safe_stem(theme_id or clean_name)
    if chosen in PALETTES:
        raise ThemeError(f"{chosen!r} is a built-in theme")
    payload: dict[str, Any] = {
        "id": chosen,
        "display_name": clean_name,
        "palette": palette,
        "document_layout": document_layout or "corporate",
    }
    if typography is not None:
        payload["typography"] = _theme_style.parse_typography(
            typography, "typography"
        )
    if callouts is not None:
        payload["callouts"] = _theme_style.parse_callouts(callouts, "callouts")
    directory = user_themes_dir()
    directory.mkdir(parents=True, exist_ok=True)
    (directory / f"{chosen}.json").write_text(
        _theme_style.dump_theme(payload), encoding="utf-8"
    )
    reload_user_themes()
    return chosen


def _known(theme_id: str) -> None:
    """Refuse an id that is no theme, listing the themes."""
    if theme_id not in names():
        raise ThemeError(
            f"{theme_id!r} is not a theme; the themes are {', '.join(names())}"
        )


def read_user_theme(theme_id: str) -> UserTheme:
    """Return one custom theme as stored.

    Raises:
        ThemeError: Naming the id, when it is unknown or built-in.
    """
    _known(theme_id)
    if theme_id not in USER_STYLES:
        raise ThemeError(f"{theme_id!r} is a built-in theme, not a stored one")
    return USER_STYLES[theme_id]


def theme_palette(theme_id: str) -> dict[str, str]:
    """Return the eight colours of any theme, built-in or custom.

    Raises:
        ThemeError: Naming the id, when it is no theme. (:func:`palette`
            answers a stale id with the default; this one refuses it.)
    """
    _known(theme_id)
    return palette(theme_id)


def ensure_deletable(theme_id: str) -> None:
    """Refuse an id that is unknown or a built-in theme, by name.

    Raises:
        ThemeError: Naming the id.
    """
    if theme_id in PALETTES:
        raise ThemeError(
            f"{theme_id!r} is a built-in theme and cannot be deleted"
        )
    _known(theme_id)


def delete_user_theme(theme_id: str) -> None:
    """Delete one custom theme from the shared catalogue.

    Raises:
        ThemeError: Naming the id, when it is unknown, or a built-in theme.
    """
    ensure_deletable(theme_id)
    for path in _theme_files(user_themes_dir()):
        if path.stem == theme_id:
            path.unlink()
    reload_user_themes()


def theme_css(theme_id: str, format_id: str | None = None) -> str:
    """Return the document stylesheet of a theme.

    The identity the theme carries (:func:`document_layout`), composed with
    ``format_id`` when given, followed by the overrides of the theme's
    typography and callouts blocks.

    Raises:
        ThemeError: Naming the theme, when it is no theme or carries no
            document identity (a chrome-only palette).
        AppearanceError: When the identity or the format is not published.
    """
    _known(theme_id)
    layout = document_layout(theme_id)
    if not layout:
        raise ThemeError(
            f"{theme_id!r} paints the application chrome only and has no "
            "document identity"
        )
    css = identity_css(layout, format_id)
    stored = USER_STYLES.get(theme_id)
    return css + _theme_style.override_css(stored) if stored else css


_TEMPLATE = """
QWidget {{
    background: {surface};
    color: {text};
    font-size: 10pt;
}}
QMainWindow, QDialog {{
    background: {surface_alt};
}}
QMenuBar, QMenu, QStatusBar {{
    background: {surface};
    color: {text};
}}
QStatusBar {{
    color: {muted};
    border-top: 1px solid {border};
}}
QMenuBar::item:selected, QMenu::item:selected {{
    background: {surface_alt};
    color: {primary};
}}
QLabel {{
    background: transparent;
}}
QPushButton {{
    background: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: 7px;
    padding: 6px 14px;
}}
QPushButton:hover {{
    border-color: {accent};
    color: {primary};
}}
QPushButton:pressed {{
    background: {surface_alt};
}}
QPushButton:disabled {{
    color: {muted};
    border-color: {border};
    background: {surface_alt};
}}
QPushButton:default {{
    background: {primary};
    color: {on_primary};
    border-color: {primary};
}}
QPushButton:default:hover {{
    background: {accent};
    border-color: {accent};
}}
QLineEdit, QPlainTextEdit, QTextBrowser, QTextEdit, QComboBox {{
    background: {surface};
    color: {text};
    border: 1px solid {border};
    border-radius: 7px;
    padding: 5px 8px;
    selection-background-color: {accent};
    selection-color: {on_primary};
}}
QLineEdit:focus, QPlainTextEdit:focus, QTextBrowser:focus,
QTextEdit:focus, QComboBox:focus {{
    border-color: {accent};
}}
QComboBox QAbstractItemView {{
    background: {surface};
    border: 1px solid {border};
    selection-background-color: {accent};
    selection-color: {on_primary};
}}
QTabWidget::pane {{
    border: 1px solid {border};
    border-radius: 9px;
    background: {surface};
}}
QTabBar::tab {{
    background: {surface_alt};
    color: {muted};
    padding: 7px 16px;
    margin-right: 2px;
    border-top-left-radius: 8px;
    border-top-right-radius: 8px;
}}
QTabBar::tab:selected {{
    background: {surface};
    color: {primary};
    border-bottom: 2px solid {accent};
}}
QTabBar::tab:hover {{
    color: {primary};
}}
QTableWidget, QListWidget, QTreeWidget {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 8px;
    gridline-color: {border};
    selection-background-color: {surface_alt};
    selection-color: {primary};
}}
QHeaderView::section {{
    background: {surface_alt};
    color: {muted};
    border: none;
    border-bottom: 1px solid {border};
    padding: 6px 8px;
    font-weight: 600;
}}
QScrollBar:vertical {{
    background: {surface_alt};
    width: 12px;
    margin: 0;
}}
QScrollBar::handle:vertical {{
    background: {border};
    border-radius: 6px;
    min-height: 28px;
}}
QScrollBar::handle:vertical:hover {{
    background: {accent};
}}
QScrollBar:horizontal {{
    background: {surface_alt};
    height: 12px;
    margin: 0;
}}
QScrollBar::handle:horizontal {{
    background: {border};
    border-radius: 6px;
    min-width: 28px;
}}
QScrollBar::add-line, QScrollBar::sub-line {{
    width: 0;
    height: 0;
}}
QToolTip {{
    background: {primary};
    color: {on_primary};
    border: none;
    padding: 5px 8px;
}}
QSplitter::handle {{
    background: {border};
}}
QFrame#AppCard {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 14px;
}}
QFrame#AppCard:hover {{
    border-color: {accent};
}}
QLabel#AppBadge {{
    background: {primary};
    color: {on_primary};
    border-radius: 18px;
    font-size: 30px;
    font-weight: 800;
}}
QLabel#AppName {{
    font-size: 15px;
    font-weight: 700;
    color: {primary};
}}
QLabel#AppDesc {{
    color: {muted};
    font-size: 12px;
}}
QLabel#AppTitle {{
    font-size: 24px;
    font-weight: 800;
    color: {primary};
}}
QLabel#AppSubtitle {{
    color: {muted};
    font-size: 10pt;
}}
QPushButton#Primary {{
    background: {primary};
    color: {on_primary};
    border-color: {primary};
    font-weight: 600;
}}
QPushButton#Primary:hover {{
    background: {accent};
    border-color: {accent};
}}
QPushButton#Primary:disabled {{
    background: {surface_alt};
    color: {muted};
    border-color: {border};
}}
QPushButton:focus, QToolButton:focus {{
    border: 2px solid {accent};
}}
QToolButton:disabled {{
    color: {muted};
}}
QToolBar {{
    background: {surface};
    border: none;
    border-bottom: 1px solid {border};
    padding: 7px 10px;
    spacing: 3px;
}}
QToolBar::separator {{
    background: {border};
    width: 1px;
    margin: 6px 8px;
}}
QToolButton {{
    background: transparent;
    color: {text};
    border: none;
    border-radius: 7px;
    padding: 7px 12px;
}}
QToolButton:hover {{
    background: {surface_alt};
    color: {primary};
}}
QToolButton:pressed {{
    background: {border};
}}
QToolButton:checked {{
    background: {surface_alt};
    color: {primary};
}}
QToolButton::menu-indicator {{
    image: none;
    width: 0;
}}
QFrame#HeaderCard {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 16px;
}}
QFrame#Footer {{
    background: {surface_alt};
    border: 1px solid {border};
    border-radius: 12px;
}}
QLabel#Eyebrow {{
    color: {accent};
    font-size: 10px;
    font-weight: 700;
    letter-spacing: 1px;
}}
QLabel#SectionTitle {{
    color: {primary};
    font-size: 16px;
    font-weight: 700;
}}
QLabel#Muted {{
    color: {muted};
    font-size: 10pt;
}}
QDialog QLabel#DialogTitle {{
    color: {primary};
    font-size: 20px;
    font-weight: 700;
}}
QPushButton#Quiet {{
    background: transparent;
    color: {muted};
    border: none;
    padding: 6px 10px;
}}
QPushButton#Quiet:hover {{
    background: {surface_alt};
    color: {primary};
}}
QWidget#AppHeader {{
    background: {surface};
    border-bottom: 1px solid {border};
}}
QLabel#AppHeaderLogo {{
    background: transparent;
    border-radius: 9px;
}}
QLabel#AppHeaderTitle {{
    color: {primary};
    font-size: 15px;
    font-weight: 800;
}}
QLabel#AppHeaderSubtitle {{
    color: {muted};
    font-size: 10pt;
}}
QDockWidget {{
    color: {text};
    titlebar-close-icon: none;
    titlebar-normal-icon: none;
}}
QDockWidget::title {{
    background: {surface_alt};
    color: {muted};
    padding: 7px 10px;
    border-bottom: 1px solid {border};
    font-weight: 600;
}}
QGroupBox {{
    background: {surface};
    border: 1px solid {border};
    border-radius: 10px;
    margin-top: 12px;
    padding-top: 10px;
    font-weight: 700;
    color: {primary};
}}
QGroupBox::title {{
    subcontrol-origin: margin;
    left: 12px;
    padding: 0 5px;
}}
QCheckBox {{
    spacing: 8px;
}}
QProgressBar {{
    background: {surface_alt};
    border: 1px solid {border};
    border-radius: 4px;
    text-align: center;
    color: {muted};
}}
QProgressBar::chunk {{
    background: {accent};
    border-radius: 4px;
}}
"""


def palette(name: str) -> Theme:
    """Return one palette, falling back to the default.

    Args:
        name: The theme name.

    Returns:
        Its colours, or the default theme's when the name is unknown.
        An unknown name is a stale stored choice, not an error worth
        refusing to draw a window over.
    """
    return dict(
        USER_THEMES.get(
            name, PALETTES.get(name, PALETTES[DEFAULT_THEME])
        )
    )


def qss(name: str = DEFAULT_THEME) -> str:
    """Build the stylesheet for one theme.

    Args:
        name: The theme name.

    Returns:
        The Qt Style Sheet text.
    """
    return _TEMPLATE.format(**palette(name))


def apply(app: object, name: str = DEFAULT_THEME) -> None:
    """Apply one theme to a running Qt application.

    Args:
        app: Any object with ``setStyleSheet`` -- normally a
            ``QApplication``. Kept duck-typed so this module never
            imports Qt.
        name: The theme name. An unknown one falls back to the default.
    """
    if app is None:
        # A window built without a live QApplication (a test, a headless
        # import) has nothing to paint; a missing app is not an error.
        return
    app.setStyleSheet(qss(name))  # type: ignore[attr-defined]
    # The document theme changed, so the chrome block must be rebuilt even
    # when its own name did not.
    with contextlib.suppress(AttributeError):
        app._epy_chrome_name = None  # type: ignore[attr-defined]


_CHROME_MARKER = "/* ePy craft chrome */"


def apply_chrome(app: object, name: str = DEFAULT_THEME) -> None:
    """Append the modern chrome over an application's document theme.

    Reports, Slides and Papers paint their document theme through their
    own catalogue. The chrome still needs one family look, so this adds
    the shared stylesheet after the document stylesheet without touching
    the document CSS. Re-applying replaces the previous chrome block
    instead of growing the stylesheet.
    """
    if app is None:
        return
    if getattr(app, "_epy_chrome_name", None) == name:
        return
    current = getattr(app, "styleSheet", lambda: "")()
    base = current.split(_CHROME_MARKER, 1)[0]
    app.setStyleSheet(base + _CHROME_MARKER + qss(name))  # type: ignore[attr-defined]
    with contextlib.suppress(AttributeError):
        app._epy_chrome_name = name  # type: ignore[attr-defined]


reload_user_themes()
