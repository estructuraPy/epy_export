"""Shared theme catalogue, editor, gallery and menu for the ePy suite."""

from __future__ import annotations

import os
from collections.abc import Callable, Sequence
from typing import Any, Protocol

from PySide6.QtCore import QSettings, QSize, Qt
from PySide6.QtGui import QAction, QActionGroup, QColor, QIcon, QPixmap
from PySide6.QtWidgets import (
    QColorDialog,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMenu,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .._core._styles._identity_css import identity_css
from ..epy_suite_connect._contracts._engine import appearances
from . import _theme
from ._theme_blocks import CalloutsGroup, TypographyGroup
from ._theme_preview import ThemePreview
from ._theme_style import ThemeError, contrast, identity_values
from .appearance_gallery import AppearanceGallery
from .theme_store import DefaultsOwner, DoorThemeStore, ThemeStore

_EDITOR_THUMBNAIL = QSize(68, 88)
_EDITOR_GALLERY_HEIGHT = 230

__all__ = [
    "SettingsReader",
    "ThemeController",
    "ThemeEditorDialog",
    "ThemeGalleryDialog",
    "initial_theme",
    "theme_swatch",
    "theme_thumbnail",
]

_LABELS = {
    "en": {
        "menu": "Theme",
        "browse": "Browse themes...",
        "new": "New theme...",
        "edit": "Edit current theme...",
        "delete": "Delete custom theme...",
        "default": "Use current theme as default",
        "saved": "Theme saved: {name}",
        "deleted": "Theme deleted: {name}",
        "no_custom": "No custom themes to delete.",
        "delete_title": "Delete custom theme",
        "delete_prompt": "Delete the custom theme {name}?",
        "gallery": "Themes",
        "choose": "Choose a theme:",
        "editor": "Theme editor",
        "name": "Name",
        "document_style": "Document style",
        "primary": "Primary",
        "accent": "Accent",
        "surface": "Surface",
        "surface_alt": "Secondary surface",
        "text": "Text",
        "muted": "Muted text",
        "border": "Border",
        "on_primary": "Text on primary",
        "invalid_name": "Enter a name for the theme.",
        "invalid_color": "Enter a six-digit colour such as #1d5fd1.",
        "custom": "Custom theme",
        "built_in": "Built-in theme",
    },
    "es": {
        "menu": "Tema",
        "browse": "Explorar temas...",
        "new": "Nuevo tema...",
        "edit": "Editar tema actual...",
        "delete": "Eliminar tema personalizado...",
        "default": "Usar el tema actual como predeterminado",
        "saved": "Tema guardado: {name}",
        "deleted": "Tema eliminado: {name}",
        "no_custom": "No hay temas personalizados para eliminar.",
        "delete_title": "Eliminar tema personalizado",
        "delete_prompt": "¿Eliminar el tema personalizado {name}?",
        "gallery": "Temas",
        "choose": "Elija un tema:",
        "editor": "Editor de temas",
        "name": "Nombre",
        "document_style": "Estilo del documento",
        "primary": "Primario",
        "accent": "Acento",
        "surface": "Superficie",
        "surface_alt": "Superficie secundaria",
        "text": "Texto",
        "muted": "Texto atenuado",
        "border": "Borde",
        "on_primary": "Texto sobre primario",
        "invalid_name": "Escriba un nombre para el tema.",
        "invalid_color": "Escriba un color de seis dígitos, "
        "por ejemplo #1d5fd1.",
        "custom": "Tema personalizado",
        "built_in": "Tema incluido",
    },
}

_NEW_THEME_LAYOUT = "corporate"
"""The document style a new theme starts on when its base names none."""

_COLOR_KEYS = (
    "primary",
    "accent",
    "surface",
    "surface_alt",
    "text",
    "muted",
    "border",
    "on_primary",
)


def _tr(language: str, key: str, **values: object) -> str:
    """Translate one shared label."""
    table = _LABELS.get(language, _LABELS["en"])
    text = table.get(key, _LABELS["en"].get(key, key))
    return text.format(**values) if values else text


class SettingsReader(Protocol):
    """What the startup choice reads: a ``QSettings`` or a ``value`` lookup."""

    def value(self, key: str, default: Any = ..., /) -> Any:
        """Return the stored value of ``key``."""
        ...


def initial_theme(
    settings: SettingsReader,
    key: str = "theme",
    *,
    store: ThemeStore | None = None,
) -> str:
    """Return the theme a window should use at startup.

    Args:
        settings: Where the stored choice and the default live.
        key: The settings key of the theme.
        store: The app's catalogue. When given, the stored default and the
            stored choice are honoured if the STORE offers them (a custom
            theme included) and the store's fallback ends the search; when
            omitted, the door's own catalogue answers.
    """
    choices = _theme.names() if store is None else store.ids()
    default = str(settings.value(f"{key}_default", "") or "")
    if default in choices:
        return default
    stored = str(settings.value(key, "") or "")
    if stored in choices:
        return stored
    return _theme.DEFAULT_THEME if store is None else store.fallback_id()


def theme_swatch(
    name: str, size: int = 76, *, store: ThemeStore | None = None
) -> QPixmap:
    """Draw a small colour swatch for a theme.

    Args:
        name: A theme id of ``store``.
        size: The swatch width in pixels.
        store: Where the theme lives; the door's catalogue when omitted.
    """
    source = store if store is not None else DoorThemeStore()
    colors = source.palette(name)
    pixmap = QPixmap(size, int(size * 0.68))
    pixmap.fill(QColor(colors["surface"]))
    from PySide6.QtGui import QPainter  # noqa: PLC0415

    painter = QPainter(pixmap)
    painter.fillRect(0, 0, size, int(size * 0.24), QColor(colors["primary"]))
    painter.fillRect(
        int(size * 0.08),
        int(size * 0.32),
        int(size * 0.84),
        int(size * 0.14),
        QColor(colors["surface_alt"]),
    )
    painter.fillRect(
        int(size * 0.08),
        int(size * 0.53),
        int(size * 0.52),
        int(size * 0.09),
        QColor(colors["muted"]),
    )
    painter.fillRect(
        int(size * 0.08),
        int(size * 0.66),
        int(size * 0.66),
        int(size * 0.08),
        QColor(colors["border"]),
    )
    painter.fillRect(
        int(size - 22),
        int(size * 0.32),
        14,
        14,
        QColor(colors["accent"]),
    )
    painter.end()
    return pixmap


class ThemeEditorDialog(QDialog):
    """Create or edit one custom suite theme."""

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        base_theme_id: str | None = None,
        edit_id: str | None = None,
        language: str = "es",
        store: ThemeStore | None = None,
    ) -> None:
        super().__init__(parent)
        self._language = language
        self._edit_id = edit_id
        self._store: ThemeStore = (
            store if store is not None else DoorThemeStore()
        )
        self._colors: dict[str, str] = dict(
            self._store.palette(
                edit_id or base_theme_id or self._store.fallback_id()
            )
        )
        self.setWindowTitle(_tr(language, "editor"))
        self.setMinimumWidth(430)
        layout = QVBoxLayout(self)
        form = QFormLayout()
        self.name_edit = QLineEdit(self)
        if edit_id:
            self.name_edit.setText(self._store.display_name(edit_id))
        form.addRow(QLabel(_tr(language, "name")), self.name_edit)
        styles = appearances()
        carried = self._store.document_layout(edit_id) if edit_id else ""
        self.layout_gallery = AppearanceGallery(
            "identity",
            language=language,
            size=_EDITOR_THUMBNAIL,
            current_id=carried
            or (
                base_theme_id
                if base_theme_id in styles
                else _NEW_THEME_LAYOUT
            ),
            parent=self,
        )
        self.layout_gallery.setMinimumHeight(_EDITOR_GALLERY_HEIGHT)
        form.addRow(
            QLabel(_tr(language, "document_style")), self.layout_gallery
        )
        self._buttons: dict[str, QPushButton] = {}
        for key in _COLOR_KEYS:
            button = QPushButton(self)
            button.setFixedHeight(30)
            button.clicked.connect(
                lambda _checked=False, color_key=key: self._pick(color_key)
            )
            self._buttons[key] = button
            form.addRow(QLabel(_tr(language, key)), button)
            self._paint(key)
        layout.addLayout(form)
        self._stored = self._store.stored(edit_id) if edit_id else None
        self._identity = carried or (
            base_theme_id if base_theme_id in styles else _NEW_THEME_LAYOUT
        )
        self.typography_group = TypographyGroup(language, self)
        self.callouts_group = CalloutsGroup(language, self)
        layout.addWidget(self.typography_group)
        layout.addWidget(self.callouts_group)
        self.preview = ThemePreview(language, self)
        layout.addWidget(self.preview)
        self._load_blocks()
        self.layout_gallery.chosen.connect(self._on_identity)
        self.typography_group.changed.connect(self.refresh_preview)
        self.callouts_group.changed.connect(self.refresh_preview)
        self.refresh_preview()
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def _load_blocks(self) -> None:
        """Start each optional section from the stored theme or the identity.

        A section the edited theme stores starts checked with its values;
        any other starts unchecked on the values its identity sets.
        """
        typography, callouts = identity_values(identity_css(self._identity))
        stored = self._stored
        has_typography = stored is not None and stored.typography is not None
        has_callouts = stored is not None and stored.callouts is not None
        if stored is not None and stored.typography is not None:
            typography = stored.typography
        if stored is not None and stored.callouts is not None:
            callouts = stored.callouts
        self.typography_group.set_values(typography)
        self.typography_group.setChecked(has_typography)
        self.callouts_group.set_values(callouts)
        self.callouts_group.setChecked(has_callouts)

    def refresh_preview(self) -> None:
        """Restyle the live preview from the values now in the editor."""
        self.preview.show_theme(
            self._colors, self.typography_values(), self.callouts_values()
        )

    def _on_identity(self, identity_id: str) -> None:
        """Re-seed the sections that are off when the style changes."""
        self._identity = identity_id
        typography, callouts = identity_values(identity_css(identity_id))
        if not self.typography_group.isChecked():
            self.typography_group.set_values(typography)
        if not self.callouts_group.isChecked():
            self.callouts_group.set_values(callouts)

    def typography_values(self) -> dict[str, Any] | None:
        """Return the typography block, or ``None`` when its section is off."""
        return self.typography_group.values()

    def callouts_values(self) -> dict[str, dict[str, str]] | None:
        """Return the callouts block, or ``None`` when its section is off."""
        return self.callouts_group.values()

    def _paint(self, key: str) -> None:
        self._buttons[key].setText(self._colors[key])
        self._buttons[key].setStyleSheet(
            f"background: {self._colors[key]}; "
            f"color: {contrast(self._colors[key])};"
        )

    def _pick(self, key: str) -> None:
        chosen = QColorDialog.getColor(
            QColor(self._colors[key]),
            self,
            _tr(self._language, key),
        )
        if chosen.isValid():
            self._colors[key] = chosen.name()
            self._paint(key)
            self.refresh_preview()

    def _accept(self) -> None:
        if not self.name_edit.text().strip():
            QMessageBox.warning(
                self,
                _tr(self._language, "editor"),
                _tr(self._language, "invalid_name"),
            )
            return
        try:
            _theme.validate_palette(self._colors)
        except ValueError:
            QMessageBox.warning(
                self,
                _tr(self._language, "editor"),
                _tr(self._language, "invalid_color"),
            )
            return
        self.accept()

    def theme_name(self) -> str:
        """Return the typed display name."""
        return self.name_edit.text().strip()

    def palette_values(self) -> dict[str, str]:
        """Return the eight selected colours."""
        return dict(self._colors)

    def edit_id(self) -> str | None:
        """Return the custom id being edited."""
        return self._edit_id

    def document_layout(self) -> str:
        """Return the chosen epy_docs layout."""
        return self.layout_gallery.current_id()


class ThemeGalleryDialog(QDialog):
    """Pick a theme from visual swatches."""

    _ROLE = 0x0100

    def __init__(
        self,
        parent: QWidget | None = None,
        *,
        current_id: str | None = None,
        language: str = "es",
        store: ThemeStore | None = None,
    ) -> None:
        super().__init__(parent)
        self._language = language
        source: ThemeStore = store if store is not None else DoorThemeStore()
        self.setWindowTitle(_tr(language, "gallery"))
        self.setMinimumSize(620, 450)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(_tr(language, "choose")))
        self._list = QListWidget(self)
        self._list.setViewMode(QListWidget.ViewMode.IconMode)
        self._list.setIconSize(QSize(76, int(76 * 0.68)))
        self._list.setResizeMode(QListWidget.ResizeMode.Adjust)
        self._list.setMovement(QListWidget.Movement.Static)
        self._list.setSpacing(14)
        self._list.setUniformItemSizes(True)
        self._list.itemDoubleClicked.connect(lambda _item: self.accept())
        for name in source.ids():
            item = QListWidgetItem(source.display_name(name))
            item.setIcon(QIcon(theme_swatch(name, store=source)))
            item.setData(self._ROLE, name)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            self._list.addItem(item)
            if name == current_id:
                self._list.setCurrentItem(item)
        if self._list.currentItem() is None and self._list.count():
            self._list.setCurrentRow(0)
        layout.addWidget(self._list)
        buttons = QDialogButtonBox(
            QDialogButtonBox.StandardButton.Ok
            | QDialogButtonBox.StandardButton.Cancel,
            self,
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

    def selected_theme_id(self) -> str | None:
        """Return the selected theme id, if any."""
        item = self._list.currentItem()
        return None if item is None else str(item.data(self._ROLE))


class ThemeController:
    """One app's theme menu, persisted selection and default."""

    def __init__(
        self,
        app: object | None,
        settings: QSettings,
        *,
        key: str = "theme",
        namespace: str | None = None,
        language: str = "es",
        on_apply: Callable[[str], None] | None = None,
        parent: QWidget | None = None,
        store: ThemeStore | None = None,
        theme_radios: bool,
    ) -> None:
        """Hold the menu's state.

        Args:
            app: The ``QApplication`` themed; the running one when ``None``.
            settings: Where the choice and the default are stored.
            key: The settings key of the theme.
            namespace: The user-theme folder namespace, when the app has one.
            language: ``es`` or ``en``, for the menu labels.
            on_apply: Called with the theme id to restyle the app; the
                shared stylesheet is applied when omitted.
            parent: The parent of the dialogs and message boxes.
            store: The app's catalogue; the door's own when omitted.
            theme_radios: Whether the menu lists every theme as a radio
                entry. Required: an app that offers the appearance gallery
                says ``False`` and shows thumbnails only; one without it
                says ``True``.
        """
        if namespace:
            _theme.use_namespace(namespace)
        if app is None:
            from PySide6.QtWidgets import QApplication  # noqa: PLC0415

            app = QApplication.instance()
        self.app = app
        self.settings = settings
        self.key = key
        self.language = language
        self._on_apply = on_apply
        self._parent = parent
        self._theme_radios = theme_radios
        self._keep: tuple[QAction, ...] = ()
        self.store: ThemeStore = (
            store if store is not None else DoorThemeStore()
        )
        self.menu: QMenu | None = None
        self.actions: dict[str, QAction] = {}

    def _owner(self) -> QWidget:
        """Return the parent of a message box, which Qt lets be absent."""
        # The PySide6 stubs type the parent of QMessageBox and QInputDialog
        # statics as QWidget; the C++ signatures take a nullable pointer.
        return self._parent  # pyright: ignore[reportReturnType] - stub gap

    def current(self) -> str:
        """Return the theme in force."""
        choices = self.store.ids()
        stored = str(self.settings.value(self.key, "") or "")
        if stored in choices:
            return stored
        return self._initial(choices)

    def _initial(self, choices: list[str]) -> str:
        """Return the startup theme if offered, else the store's fallback."""
        started = initial_theme(self.settings, self.key, store=self.store)
        return started if started in choices else self.store.fallback_id()

    def default(self) -> str:
        """Return the explicitly selected default theme."""
        value = str(self.settings.value(f"{self.key}_default", "") or "")
        return value if value in self.store.ids() else ""

    def attach(self, menu: QMenu, *, keep: Sequence[QAction] = ()) -> None:
        """Populate and keep one application menu in sync.

        Args:
            menu: The menu to fill.
            keep: Actions of the app that stay in the menu, at the top and
                in this order, when the controller rebuilds its own
                entries; the controller never removes them.
        """
        self.menu = menu
        self._keep = tuple(keep)
        menu.setTitle(_tr(self.language, "menu"))
        self.populate()

    def populate(self) -> None:
        """Rebuild the theme menu from the current catalogue."""
        if self.menu is None:
            return
        for stale in self.menu.actions():
            if stale not in self._keep:
                self.menu.removeAction(stale)
                if stale.parent() is self.menu:
                    stale.deleteLater()
        self.actions = {}
        self.group = QActionGroup(self.menu)
        self.group.setExclusive(True)
        current = self.current()
        if self._keep:
            self.menu.addSeparator()
        if self._theme_radios:
            for name in self.store.ids():
                action = QAction(self.store.display_name(name), self.menu)
                action.setCheckable(True)
                action.setChecked(name == current)
                action.triggered.connect(
                    lambda _checked=False, chosen=name: self.apply(chosen)
                )
                self.group.addAction(action)
                self.menu.addAction(action)
                self.actions[name] = action
            self.menu.addSeparator()
        browse = QAction(_tr(self.language, "browse"), self.menu)
        browse.triggered.connect(self.browse)
        self.menu.addAction(browse)
        new = QAction(_tr(self.language, "new"), self.menu)
        new.triggered.connect(self.create)
        self.menu.addAction(new)
        edit = QAction(_tr(self.language, "edit"), self.menu)
        edit.triggered.connect(lambda _checked=False: self.edit())
        self.menu.addAction(edit)
        delete = QAction(_tr(self.language, "delete"), self.menu)
        delete.triggered.connect(lambda _checked=False: self.delete())
        self.menu.addAction(delete)
        self.menu.addSeparator()
        self.default_action = QAction(
            _tr(self.language, "default"), self.menu
        )
        self.default_action.setCheckable(True)
        self.default_action.setChecked(
            bool(self.default()) and self.default() == current
        )
        self.default_action.triggered.connect(self.set_default)
        self.menu.addAction(self.default_action)

    def sync(self) -> None:
        """Tick the active theme and the default marker."""
        current = self.current()
        for name, action in self.actions.items():
            action.setChecked(name == current)
        if getattr(self, "default_action", None) is not None:
            self.default_action.setChecked(
                bool(self.default()) and self.default() == current
            )

    def apply(self, name: str, *, persist: bool = True) -> None:
        """Apply and remember one theme."""
        if name not in self.store.ids():
            return
        if persist:
            self.settings.setValue(self.key, name)
        os.environ["EPY_SUITE_DOCUMENT_LAYOUT"] = self.store.document_layout(
            name
        )
        if self._on_apply is not None:
            self._on_apply(name)
        else:
            from epy_export import apply_theme  # noqa: PLC0415

            apply_theme(self.app, name)
        self.sync()

    def apply_initial(self) -> None:
        """Apply the startup theme."""
        self.apply(self._initial(self.store.ids()), persist=False)

    def browse(self) -> None:
        """Apply a theme chosen from the gallery."""
        dialog = ThemeGalleryDialog(
            self._parent,
            current_id=self.current(),
            language=self.language,
            store=self.store,
        )
        if dialog.exec() == QDialog.DialogCode.Accepted:
            chosen = dialog.selected_theme_id()
            if chosen:
                self.apply(chosen)

    def create(self) -> None:
        """Create a custom theme."""
        dialog = ThemeEditorDialog(
            self._parent,
            base_theme_id=self.current(),
            language=self.language,
            store=self.store,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            theme_id = self.store.save(
                dialog.theme_name(),
                dialog.palette_values(),
                theme_id=None,
                document_layout=dialog.document_layout(),
                typography=dialog.typography_values(),
                callouts=dialog.callouts_values(),
            )
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self._owner(), _tr(self.language, "editor"), str(exc)
            )
            return
        self.populate()
        self.apply(theme_id)

    def edit(self, theme_id: str | None = None) -> None:
        """Edit a custom theme, or clone a bundled one.

        Args:
            theme_id: The theme to edit; the one in force when omitted.

        Raises:
            ValueError: Naming the theme, when it is not one of the
                catalogue's themes.
        """
        current = self.current() if theme_id is None else theme_id
        if current not in self.store.ids():
            raise ValueError(
                f"{current!r} is not a theme; the themes are "
                f"{', '.join(self.store.ids())}."
            )
        custom = self.store.is_custom(current)
        dialog = ThemeEditorDialog(
            self._parent,
            base_theme_id=None if custom else current,
            edit_id=current if custom else None,
            language=self.language,
            store=self.store,
        )
        if dialog.exec() != QDialog.DialogCode.Accepted:
            return
        try:
            theme_id = self.store.save(
                dialog.theme_name(),
                dialog.palette_values(),
                theme_id=dialog.edit_id(),
                document_layout=dialog.document_layout(),
                typography=dialog.typography_values(),
                callouts=dialog.callouts_values(),
            )
        except (OSError, ValueError) as exc:
            QMessageBox.warning(
                self._owner(), _tr(self.language, "editor"), str(exc)
            )
            return
        self.populate()
        self.apply(theme_id)

    def delete(self, theme_id: str | None = None) -> None:
        """Delete one custom theme after confirming.

        Args:
            theme_id: The theme to delete; when omitted the user picks one
                from a list of the custom themes.

        Raises:
            ThemeError: Naming the id, when ``theme_id`` is unknown or a
                built-in theme. Nothing is asked or deleted then.
        """
        if theme_id is None:
            chosen = self._pick_custom()
            if chosen is None:
                return
            theme_id = chosen
        elif theme_id not in self.store.ids():
            raise ThemeError(
                f"{theme_id!r} is not a theme; the themes are "
                f"{', '.join(self.store.ids())}"
            )
        elif not self.store.is_custom(theme_id):
            raise ThemeError(
                f"{theme_id!r} is a built-in theme and cannot be deleted"
            )
        name = self.store.display_name(theme_id)
        if (
            QMessageBox.question(
                self._owner(),
                _tr(self.language, "delete_title"),
                _tr(self.language, "delete_prompt", name=name),
            )
            != QMessageBox.StandardButton.Yes
        ):
            return
        self.store.delete(theme_id)
        if self.settings.value(self.key, "") == theme_id:
            self.settings.setValue(self.key, self.store.fallback_id())
        if self.settings.value(f"{self.key}_default", "") == theme_id:
            self.settings.setValue(f"{self.key}_default", "")
        self.populate()
        self.apply(self.current())

    def _pick_custom(self) -> str | None:
        """Ask which custom theme to delete; ``None`` if none or cancelled."""
        custom = self.store.custom_ids()
        if not custom:
            QMessageBox.information(
                self._owner(),
                _tr(self.language, "menu"),
                _tr(self.language, "no_custom"),
            )
            return None
        labels = [self.store.display_name(name) for name in custom]
        choice, accepted = QInputDialog.getItem(
            self._owner(),
            _tr(self.language, "delete_title"),
            _tr(self.language, "menu"),
            labels,
            0,
            False,
        )
        if not accepted or not choice:
            return None
        return custom[labels.index(choice)]

    def set_default(self) -> None:
        """Remember the current theme, and what the store owns, as default."""
        self.settings.setValue(f"{self.key}_default", self.current())
        if isinstance(self.store, DefaultsOwner):
            for key, value in self.store.extra_defaults().items():
                self.settings.setValue(key, value)
        self.sync()

    def set_language(self, language: str) -> None:
        """Retranslate the menu without changing the theme."""
        self.language = language
        if self.menu is not None:
            self.menu.setTitle(_tr(language, "menu"))
        self.populate()


def theme_thumbnail(name: str, size: QSize | None = None) -> QPixmap:
    """Return the miniature of any theme: custom, bundled or chrome-only.

    Args:
        name: A theme id, as ``names()`` lists them.
        size: The pixmap size; the identity thumbnail size when omitted.

    Raises:
        ValueError: When ``name`` is no theme.
    """
    from epy_export._ui._thumbnails import (  # noqa: PLC0415
        IDENTITY_THUMBNAIL,
        custom_thumbnail,
    )

    tile = _theme.theme_tile(name)
    return custom_thumbnail(tile, size or IDENTITY_THUMBNAIL)
