"""The view modes every editor with a preview shares.

Three modes: the source only, the source beside the preview, and the preview
only (read mode: the source is hidden and cannot be edited). One
:class:`ViewModes` belongs to a window. The window gives it every pair of
source and preview widgets it owns, the actions that change the text, and
puts its actions on a toolbar. The chosen mode is kept per application.

The modes, their shortcuts and their labels are declared in
``_config/_settings/view_modes.epyson``.
"""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from PySide6.QtCore import QObject, QSettings, Signal
from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import QMenu, QToolBar, QWidget
from shiboken6 import isValid

from epy_export._core._identities import ORGANIZATION
from epy_export._core._loaders import read_setting

SOURCE_VIEW = "source"
SPLIT_VIEW = "split"
PREVIEW_VIEW = "preview"

#: The settings key, inside an application's own store, of the chosen mode.
_KEY = "view_mode"


class ViewModes(QObject):
    """The source / split / preview switch of one window."""

    #: Emitted with the new mode each time it changes.
    modeChanged = Signal(str)  # noqa: N815 (Qt signal naming)

    def __init__(
        self,
        app_name: str,
        language: Callable[[], str],
        parent: QWidget,
    ) -> None:
        """Build the three actions and restore the application's mode.

        Args:
            app_name: The application whose settings keep the mode.
            language: Returns the interface language (``"es"`` or ``"en"``).
            parent: The window; it receives the shortcuts.

        Raises:
            ValueError: If the stored or declared mode is not a view mode.
        """
        super().__init__(parent)
        spec = read_setting("view_modes")
        self._modes: dict[str, dict[str, str]] = spec["modes"]
        self._language = language
        self._settings = QSettings(ORGANIZATION, app_name)
        self._mode = self._known(
            str(self._settings.value(_KEY, spec["default_mode"]))
        )
        #: Pairs of (source, preview, whether the source was read-only).
        self._panes: list[tuple[Any, QWidget, bool]] = []
        self._guarded: list[Any] = []
        self._group = QActionGroup(self)
        self._actions: dict[str, QAction] = {}
        for mode, declared in self._modes.items():
            action = QAction(self._group)
            action.setCheckable(True)
            action.setChecked(mode == self._mode)
            action.setShortcut(QKeySequence(declared["shortcut"]))
            action.triggered.connect(
                lambda _checked=False, m=mode: self.set_mode(m)
            )
            self._actions[mode] = action
        parent.addActions(list(self._actions.values()))
        self.retranslate()

    @property
    def mode(self) -> str:
        """Return the active view mode."""
        return self._mode

    def action(self, mode: str) -> QAction:
        """Return the action that selects ``mode``."""
        return self._actions[self._known(mode)]

    def add_to(self, bar: QToolBar) -> None:
        """Put the three mode actions on ``bar``."""
        bar.addActions(list(self._actions.values()))

    def attach(self, source: QWidget, preview: QWidget) -> None:
        """Follow the mode with this pair; attaching it twice is harmless."""
        self._prune()
        if any(pane[0] is source for pane in self._panes):
            return
        read_only = bool(getattr(source, "isReadOnly", lambda: False)())
        self._panes.append((source, preview, read_only))
        self._show(source, preview, read_only)

    def guard(self, *controls: QAction | QWidget) -> None:
        """Disable ``controls`` (actions or buttons) while in read mode."""
        self._guarded.extend(controls)
        for control in controls:
            control.setEnabled(self._mode != PREVIEW_VIEW)

    def guard_menus(self, *menus: QMenu) -> None:
        """Guard every action of ``menus`` and of their submenus.

        The actions themselves are disabled, so their shortcuts are too.
        Give it menus whose actions already exist, submenus included among
        the window's children.
        """
        # QAction.menu() hands the submenu's ownership to Python, which then
        # deletes it; the window's own menus are matched by their action.
        submenus = self.parent().findChildren(QMenu)
        for menu in menus:
            for action in menu.actions():
                submenu = next(
                    (m for m in submenus if m.menuAction() == action), None
                )
                if submenu is not None:
                    self.guard_menus(submenu)
                elif not action.isSeparator():
                    self.guard(action)

    def set_mode(self, mode: str) -> None:
        """Switch to ``mode``, apply it and keep it for the next session.

        Raises:
            ValueError: If ``mode`` is not a view mode.
        """
        self._mode = self._known(mode)
        self._settings.setValue(_KEY, mode)
        self._actions[mode].setChecked(True)
        self._prune()
        for source, preview, read_only in self._panes:
            self._show(source, preview, read_only)
        for control in self._guarded:
            control.setEnabled(mode != PREVIEW_VIEW)
        self.modeChanged.emit(mode)

    def retranslate(self) -> None:
        """Relabel the actions in the current interface language."""
        language = self._language()
        for mode, action in self._actions.items():
            declared = self._modes[mode]
            action.setText(declared[language])
            shortcut = declared["shortcut"]
            action.setToolTip(f"{declared[f'tip_{language}']} ({shortcut})")

    def _known(self, mode: str) -> str:
        """Return ``mode``, refusing by name one that is not declared."""
        if mode not in self._modes:
            names = ", ".join(self._modes)
            raise ValueError(f"unknown view mode {mode!r}; expected {names}")
        return mode

    def _prune(self) -> None:
        """Forget what Qt has destroyed (closed tabs, rebuilt menus)."""
        self._guarded = [c for c in self._guarded if isValid(c)]
        self._panes = [
            pane
            for pane in self._panes
            if isValid(pane[0]) and isValid(pane[1])
        ]

    def _show(self, source: Any, preview: QWidget, read_only: bool) -> None:
        """Apply the active mode to one pair."""
        reading = self._mode == PREVIEW_VIEW
        if hasattr(source, "setReadOnly"):
            source.setReadOnly(read_only or reading)
        source.setVisible(not reading)
        preview.setVisible(self._mode != SOURCE_VIEW)
