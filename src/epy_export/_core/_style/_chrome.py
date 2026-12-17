"""Colour arithmetic and Qt-free chrome styling shared by the applications.

The four applications build a ``Theme`` from an identity of ``epy_docs``
and style their window chrome from it. The colour maths, the callout
colours, the ``:root`` block and the Qt stylesheet are
the same in every one of them, so they live here once; each application
keeps only the part that is its own (its ``Theme`` type and what it adds).
Nothing here imports Qt.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

__all__ = [
    "CALLOUT_KINDS",
    "ThemeDeclarationError",
    "blend",
    "callout_colours",
    "chrome_qss",
    "contrast_text",
    "darken",
    "hex_to_rgb",
    "is_dark",
    "lighten",
    "require_var",
    "rgb_to_hex",
    "root_block",
    "themed_qss",
]

#: The callout kinds every identity colours.
CALLOUT_KINDS: tuple[str, ...] = (
    "note",
    "tip",
    "warning",
    "important",
    "caution",
)

#: Luminance below which a colour reads as a dark background.
_DARK_LUMINANCE = 0.5


class ThemeDeclarationError(LookupError):
    """A theme leaves out a value that something cannot be built without."""


def require_var(
    declared: Mapping[str, str],
    key: str,
    theme_id: str,
    *,
    what: str = "CSS variable",
) -> str:
    """Return the value ``key`` a theme declares.

    Args:
        declared: The theme's variables (or palette roles) by name.
        key: The name wanted.
        theme_id: The theme's id, named in the error.
        what: What kind of name it is, named in the error.

    Returns:
        The value.

    Raises:
        ThemeDeclarationError: Naming the theme and the name, when the
            theme does not declare it.
    """
    if key not in declared:
        raise ThemeDeclarationError(
            f"theme {theme_id!r} declares no {what} {key!r}"
        )
    return declared[key]


def hex_to_rgb(hex_color: str) -> tuple[int, int, int]:
    """Convert ``#RRGGBB`` to an ``(r, g, b)`` int triplet."""
    h = hex_color.lstrip("#")
    return (int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16))


def rgb_to_hex(arr: list[int] | tuple[int, int, int]) -> str:
    """Convert an ``[r, g, b]`` triplet (0-255 ints) to ``#RRGGBB``."""
    r, g, b = (int(arr[0]), int(arr[1]), int(arr[2]))
    return f"#{r:02X}{g:02X}{b:02X}"


def blend(c1: str, c2: str, t: float) -> str:
    """Linear blend: ``t=0`` is ``c1``, ``t=1`` is ``c2``.

    Args:
        c1: Source hex colour.
        c2: Target hex colour.
        t: Blend weight toward ``c2`` in [0, 1].

    Returns:
        Blended ``#RRGGBB`` hex string (channels truncated, upper case).
    """
    r1, g1, b1 = hex_to_rgb(c1)
    r2, g2, b2 = hex_to_rgb(c2)
    r = int(r1 + (r2 - r1) * t)
    g = int(g1 + (g2 - g1) * t)
    b = int(b1 + (b2 - b1) * t)
    return f"#{r:02X}{g:02X}{b:02X}"


def lighten(c: str, t: float) -> str:
    """Mix ``c`` toward white by factor ``t`` in [0, 1]."""
    return blend(c, "#FFFFFF", t)


def darken(c: str, t: float) -> str:
    """Mix ``c`` toward black by factor ``t`` in [0, 1]."""
    return blend(c, "#000000", t)


def is_dark(c: str) -> bool:
    """Return True if ``c`` has WCAG relative luminance below 0.5."""
    r, g, b = (v / 255 for v in hex_to_rgb(c))
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) < _DARK_LUMINANCE


def contrast_text(bg_hex: str) -> str:
    """Pick black or white text for ``bg_hex`` using WCAG luminance."""
    return "#FFFFFF" if is_dark(bg_hex) else "#000000"


def callout_colours(callouts: Any, page: str) -> dict[str, str]:
    """Derive per-callout colours from an identity's callout block.

    The border is the owner's colour for the kind; the background is that
    colour thinned toward the page by the owner's ``fill_alpha``.

    Args:
        callouts: The identity's ``callouts`` block (``fill_alpha`` and
            ``colors`` by kind, each an ``[r, g, b]`` triplet).
        page: The page colour, as ``#RRGGBB``.

    Returns:
        ``callout-<kind>-border`` and ``callout-<kind>-bg`` by kind.
    """
    alpha = float(callouts["fill_alpha"])
    out: dict[str, str] = {}
    for kind in CALLOUT_KINDS:
        colour = rgb_to_hex(callouts["colors"][kind])
        out[f"callout-{kind}-border"] = colour
        out[f"callout-{kind}-bg"] = blend(colour, page, 1.0 - alpha)
    return out


def root_block(css_vars: Mapping[str, str]) -> str:
    """Serialise ``css_vars`` as a ``:root { ... }`` block (empty: ``""``)."""
    if not css_vars:
        return ""
    lines = [":root {"]
    for name, value in css_vars.items():
        lines.append(f"    --{name}: {value};")
    lines.append("}")
    return "\n".join(lines)


def chrome_qss(
    *,
    window: str,
    text: str,
    base: str,
    highlight: str,
    highlight_text: str,
    border: str,
) -> str:
    """Build a Qt stylesheet that covers widgets beyond ``QPalette``.

    Derives subtle tonal variants from the colours so each zone (toolbar,
    statusbar, menus, tabs, scrollbars) has a visibly distinct but
    harmonious tone.

    Args:
        window: Window background (``Window`` palette role).
        text: Window text (``WindowText``).
        base: Editor background (``Base``).
        highlight: Accent (``Highlight``).
        highlight_text: Ink over the accent (``HighlightedText``).
        border: The theme's border colour.

    Returns:
        The stylesheet.
    """
    # Fluent-style tones: flat surfaces, subtle neutral hover fills, with
    # the accent reserved for the active tab, focus and default button.
    subtle = blend(text, window, 0.94)
    subtle_strong = blend(text, window, 0.88)
    accent_tint = blend(highlight, window, 0.86)
    accent_tint_text = contrast_text(accent_tint)
    accent_hover = darken(highlight, 0.12)
    hairline = blend(border, window, 0.55)
    muted_text = blend(text, window, 0.40)

    return f"""
    QMainWindow, QDialog {{ background: {window}; color: {text}; }}

    QToolBar {{
        background: {window}; color: {text};
        border: 0; border-bottom: 1px solid {hairline};
        spacing: 2px; padding: 6px 8px;
    }}
    QToolBar::separator {{
        background: {hairline}; width: 1px; margin: 7px 6px;
    }}
    QToolButton {{
        background: transparent; color: {text};
        padding: 6px 12px; border-radius: 6px; border: none;
    }}
    QToolButton:hover {{ background: {subtle}; }}
    QToolButton:pressed {{ background: {subtle_strong}; }}
    QToolButton:checked {{
        background: {accent_tint}; color: {accent_tint_text};
    }}
    QToolButton::menu-indicator {{ image: none; width: 0; }}

    QMenuBar {{ background: {window}; color: {text}; border: 0; }}
    QMenuBar::item {{
        padding: 6px 10px; border-radius: 6px; background: transparent;
    }}
    QMenuBar::item:selected {{ background: {subtle}; }}

    QMenu {{
        background: {window}; color: {text};
        border: 1px solid {hairline}; border-radius: 8px; padding: 6px;
    }}
    QMenu::item {{ padding: 6px 28px 6px 14px; border-radius: 6px; }}
    QMenu::item:selected {{ background: {subtle}; }}
    QMenu::separator {{
        height: 1px; background: {hairline}; margin: 6px 10px;
    }}

    QTabWidget::pane {{
        background: {base}; border: 1px solid {hairline};
        border-radius: 8px;
    }}
    QTabBar {{ qproperty-drawBase: 0; }}
    QTabBar::tab {{
        background: transparent; color: {muted_text};
        padding: 8px 16px; border: 0; margin-right: 2px;
        border-top-left-radius: 8px; border-top-right-radius: 8px;
    }}
    QTabBar::tab:hover:!selected {{ background: {subtle}; color: {text}; }}
    QTabBar::tab:selected {{
        background: {base}; color: {text};
        border-bottom: 2px solid {highlight};
    }}

    QPlainTextEdit, QTextEdit, QLineEdit, QListWidget,
    QComboBox, QSpinBox, QDoubleSpinBox {{
        background: {base}; color: {text};
        border: 1px solid {hairline}; border-radius: 8px; padding: 6px 8px;
        selection-background-color: {accent_tint}; selection-color: {text};
    }}
    QPlainTextEdit:focus, QTextEdit:focus, QLineEdit:focus,
    QListWidget:focus, QComboBox:focus, QSpinBox:focus,
    QDoubleSpinBox:focus {{ border: 1px solid {highlight}; }}
    QComboBox::drop-down {{ border: 0; width: 22px; }}

    QGroupBox {{
        border: 1px solid {hairline}; border-radius: 8px;
        margin-top: 10px; padding: 10px 8px 8px;
    }}
    QGroupBox::title {{
        subcontrol-origin: margin; left: 10px; padding: 0 4px;
        color: {muted_text};
    }}
    QCheckBox, QRadioButton, QLabel {{
        color: {text}; background: transparent;
    }}

    QStatusBar {{
        background: {window}; color: {muted_text};
        border-top: 1px solid {hairline};
    }}
    QStatusBar::item {{ border: 0; }}

    QSplitter::handle {{ background: transparent; }}
    QSplitter::handle:hover {{ background: {subtle}; }}

    QScrollBar:vertical {{
        background: transparent; border: 0; width: 12px; margin: 0;
    }}
    QScrollBar:horizontal {{
        background: transparent; border: 0; height: 12px; margin: 0;
    }}
    QScrollBar::handle:vertical, QScrollBar::handle:horizontal {{
        background: {subtle_strong}; border-radius: 5px; margin: 3px;
        min-height: 32px; min-width: 32px;
    }}
    QScrollBar::handle:hover {{ background: {muted_text}; }}
    QScrollBar::add-line, QScrollBar::sub-line {{
        background: transparent; border: 0; width: 0; height: 0;
    }}
    QScrollBar::add-page, QScrollBar::sub-page {{
        background: transparent;
    }}

    QPushButton {{
        background: {subtle}; color: {text};
        border: 1px solid {hairline}; border-radius: 6px;
        padding: 6px 16px;
    }}
    QPushButton:hover {{ background: {subtle_strong}; }}
    QPushButton:pressed {{ background: {subtle_strong}; }}
    QPushButton:default {{
        background: {highlight}; color: {highlight_text};
        border-color: {highlight};
    }}
    QPushButton:default:hover {{
        background: {accent_hover}; border-color: {accent_hover};
    }}

    QToolTip {{
        background: {window}; color: {text};
        border: 1px solid {hairline}; border-radius: 6px; padding: 4px 8px;
    }}
    """


def themed_qss(
    theme_id: str,
    qt_palette: Mapping[str, str],
    css_vars: Mapping[str, str],
) -> str:
    """Build the Qt stylesheet of a theme from what it declares.

    Args:
        theme_id: The theme's id, named in the error.
        qt_palette: The theme's ``QPalette.ColorRole`` name to colour.
        css_vars: The theme's variables.

    Returns:
        The stylesheet (see :func:`chrome_qss`).

    Raises:
        ThemeDeclarationError: Naming the theme and the palette role or
            variable, when the theme leaves one out.
    """

    def role(name: str) -> str:
        return require_var(qt_palette, name, theme_id, what="palette role")

    return chrome_qss(
        window=role("Window"),
        text=role("WindowText"),
        base=role("Base"),
        highlight=role("Highlight"),
        highlight_text=role("HighlightedText"),
        border=require_var(css_vars, "border", theme_id),
    )
