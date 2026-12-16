"""The optional typography and callout sections of the theme editor.

Each section is a checkable group: unchecked, the theme carries no such
block and the document keeps what its identity sets; checked, its values
are stored with the theme (see ``_theme_style`` for the stored shape).
"""

from __future__ import annotations

from typing import Any

from PySide6.QtCore import Signal
from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtWidgets import (
    QColorDialog,
    QComboBox,
    QDoubleSpinBox,
    QGridLayout,
    QGroupBox,
    QLabel,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from epy_export._ui._theme_style import (
    CALLOUT_KINDS,
    MAX_SIZE_PT,
    MIN_SIZE_PT,
    SCALE_ROLES,
    contrast,
)

__all__ = ["CalloutsGroup", "ColorButton", "TypographyGroup"]

_WEIGHTS = tuple(range(100, 1000, 100))
"""The CSS weights a weight selector offers."""

_LABELS = {
    "en": {
        "typography": "Typography (pt)",
        "callouts": "Callout colours",
        "text_font": "Text font",
        "code_font": "Code font",
        "heading_color": "Heading colour",
        "mark_color": "Highlight colour",
        "background": "Background",
        "border": "Border",
        "h1": "Heading 1",
        "h2": "Heading 2",
        "h3": "Heading 3",
        "h4": "Heading 4",
        "h5": "Heading 5",
        "h6": "Heading 6",
        "text": "Body",
        "caption": "Caption",
        "note": "Note",
        "tip": "Tip",
        "warning": "Warning",
        "important": "Important",
        "caution": "Caution",
    },
    "es": {
        "typography": "Tipografía (pt)",
        "callouts": "Colores de los avisos",
        "text_font": "Fuente del texto",
        "code_font": "Fuente del código",
        "heading_color": "Color de los títulos",
        "mark_color": "Color del resaltado",
        "background": "Fondo",
        "border": "Borde",
        "h1": "Título 1",
        "h2": "Título 2",
        "h3": "Título 3",
        "h4": "Título 4",
        "h5": "Título 5",
        "h6": "Título 6",
        "text": "Cuerpo",
        "caption": "Pie de figura",
        "note": "Nota",
        "tip": "Sugerencia",
        "warning": "Advertencia",
        "important": "Importante",
        "caution": "Precaución",
    },
}


def _label(language: str, key: str) -> str:
    return _LABELS[language][key]


class ColorButton(QPushButton):
    """A swatch button that opens the colour picker and holds the hex."""

    colorChanged = Signal()  # noqa: N815 - Qt signal naming

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self._title = title
        self._color = "#000000"
        self.setFixedHeight(28)
        self.clicked.connect(self._pick)
        self.set_color(self._color)

    def color(self) -> str:
        """Return the held colour as ``#rrggbb``."""
        return self._color

    def set_color(self, color: str) -> None:
        """Hold and paint ``color``."""
        self._color = color.lower()
        self.setText(self._color)
        self.setStyleSheet(
            f"background: {self._color}; color: {contrast(self._color)};"
        )
        self.colorChanged.emit()

    def _pick(self) -> None:
        chosen = QColorDialog.getColor(QColor(self._color), self, self._title)
        if chosen.isValid():
            self.set_color(chosen.name())


class _BlockGroup(QGroupBox):
    """A checkable section whose body shows only while it is checked.

    Signals:
        changed: Emitted when the section is toggled or any field changes.
    """

    changed = Signal()

    def __init__(self, title: str, parent: QWidget | None = None) -> None:
        super().__init__(title, parent)
        self.setCheckable(True)
        self.setChecked(False)
        self._body = QWidget(self)
        self._body.setVisible(False)
        outer = QVBoxLayout(self)
        outer.addWidget(self._body)
        self.toggled.connect(self._body.setVisible)
        self.toggled.connect(self.changed)

    def body(self) -> QWidget:
        """Return the widget holding the section's fields."""
        return self._body


class TypographyGroup(_BlockGroup):
    """Fonts, the eight type-scale roles and two accent colours."""

    def __init__(self, language: str, parent: QWidget | None = None) -> None:
        super().__init__(_label(language, "typography"), parent)
        self._fallbacks: dict[str, str] = {}
        families = QFontDatabase.families()
        grid = QGridLayout(self.body())
        self._fonts: dict[str, QComboBox] = {}
        for row, key in enumerate(("text", "code")):
            grid.addWidget(QLabel(_label(language, f"{key}_font")), row, 0)
            combo = QComboBox(self.body())
            combo.setEditable(True)
            combo.addItems(families)
            self._fonts[key] = combo
            combo.currentTextChanged.connect(self.changed)
            grid.addWidget(combo, row, 1, 1, 2)
        self._sizes: dict[str, QDoubleSpinBox] = {}
        self._weights: dict[str, QComboBox] = {}
        for row, role in enumerate(SCALE_ROLES, start=2):
            grid.addWidget(QLabel(_label(language, role)), row, 0)
            size = QDoubleSpinBox(self.body())
            size.setRange(MIN_SIZE_PT, MAX_SIZE_PT)
            size.setDecimals(1)
            size.setSingleStep(0.5)
            self._sizes[role] = size
            size.valueChanged.connect(self.changed)
            grid.addWidget(size, row, 1)
            weight = QComboBox(self.body())
            for value in _WEIGHTS:
                weight.addItem(str(value), value)
            self._weights[role] = weight
            weight.currentIndexChanged.connect(self.changed)
            grid.addWidget(weight, row, 2)
        row = len(SCALE_ROLES) + 2
        self._colors: dict[str, ColorButton] = {}
        for offset, key in enumerate(("heading_color", "mark_color")):
            title = _label(language, key)
            grid.addWidget(QLabel(title), row + offset, 0)
            button = ColorButton(title, self.body())
            self._colors[key] = button
            button.colorChanged.connect(self.changed)
            grid.addWidget(button, row + offset, 1, 1, 2)

    def set_values(self, typography: dict[str, Any]) -> None:
        """Fill every field from a typography block."""
        fonts = typography["fonts"]
        self._fallbacks = {
            key: fonts[key]
            for key in ("text_fallback", "code_fallback")
            if key in fonts
        }
        for key, combo in self._fonts.items():
            combo.setCurrentText(fonts[key])
        for role in SCALE_ROLES:
            entry = typography["scales"][role]
            self._sizes[role].setValue(entry["size"])
            self._weights[role].setCurrentIndex(
                self._weights[role].findData(entry["weight"])
            )
        for key, button in self._colors.items():
            button.set_color(typography.get(key, button.color()))

    def values(self) -> dict[str, Any] | None:
        """Return the block as stored, or ``None`` when the section is off."""
        if not self.isChecked():
            return None
        fonts: dict[str, Any] = {
            key: combo.currentText().strip()
            for key, combo in self._fonts.items()
        }
        fonts.update(self._fallbacks)
        return {
            "fonts": fonts,
            "scales": {
                role: {
                    "size": self._sizes[role].value(),
                    "weight": self._weights[role].currentData(),
                }
                for role in SCALE_ROLES
            },
            "heading_color": self._colors["heading_color"].color(),
            "mark_color": self._colors["mark_color"].color(),
        }


class CalloutsGroup(_BlockGroup):
    """A background and a border colour for each of the five callout kinds."""

    def __init__(self, language: str, parent: QWidget | None = None) -> None:
        super().__init__(_label(language, "callouts"), parent)
        grid = QGridLayout(self.body())
        grid.addWidget(QLabel(_label(language, "background")), 0, 1)
        grid.addWidget(QLabel(_label(language, "border")), 0, 2)
        self._buttons: dict[str, tuple[ColorButton, ColorButton]] = {}
        for row, kind in enumerate(CALLOUT_KINDS, start=1):
            title = _label(language, kind)
            grid.addWidget(QLabel(title), row, 0)
            pair = (
                ColorButton(title, self.body()),
                ColorButton(title, self.body()),
            )
            self._buttons[kind] = pair
            pair[0].colorChanged.connect(self.changed)
            pair[1].colorChanged.connect(self.changed)
            grid.addWidget(pair[0], row, 1)
            grid.addWidget(pair[1], row, 2)

    def set_values(self, callouts: dict[str, dict[str, str]]) -> None:
        """Fill every colour from a callouts block."""
        for kind, (background, border) in self._buttons.items():
            background.set_color(callouts[kind]["bg"])
            border.set_color(callouts[kind]["border"])

    def values(self) -> dict[str, dict[str, str]] | None:
        """Return the block as stored, or ``None`` when the section is off."""
        if not self.isChecked():
            return None
        return {
            kind: {"bg": background.color(), "border": border.color()}
            for kind, (background, border) in self._buttons.items()
        }
