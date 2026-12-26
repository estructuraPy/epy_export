"""The main-window behaviour the Markdown editor applications share.

``epy_reports``, ``epy_slides`` and ``epy_papers`` are three windows over
the same skeleton: a tab widget of Markdown buffers, a toolbar, a templates
menu, an assistant dock and a handful of dialogs. Each used to carry its own
copy of that skeleton. :class:`EditorWindowMixin` is the single copy; an
application window lists it BEFORE ``QMainWindow`` and declares what is its
own as data (its name, the extensions it opens, its tab class and its
translation module) rather than by re-implementing the method.

Everything an application says to a person goes through the application's own
translation module (``_translations``): the English text is the catalogue key,
so the catalogues stay with the application that owns the words.
"""

from __future__ import annotations

import shutil
from collections.abc import Collection
from pathlib import Path
from typing import TYPE_CHECKING, Any, ClassVar

from PySide6.QtGui import QAction, QActionGroup, QKeySequence
from PySide6.QtWidgets import (
    QMenu,
    QMessageBox,
    QTabWidget,
    QToolBar,
    QToolButton,
)

from epy_export import zepy
from epy_export._core._files._templates import delete_template, list_templates
from epy_export._ui.view_modes import ViewModes

if TYPE_CHECKING:
    from PySide6.QtWidgets import QMainWindow

    _Base = QMainWindow
else:
    _Base = object

#: Heading levels that get a ``Ctrl+<n>`` shortcut.
HEADING_LEVELS = range(1, 7)

#: Interval, in milliseconds, a status-bar message stays up.
_STATUS_MS = 3000


def localize_asset(tab: Any, value: str) -> str:
    """Copy a picked image into the document's ``figures/`` directory.

    Returns a project-relative path (``figures/<name>``) so the logo or
    watermark travels with the document and resolves in the preview and
    every export. Values that are already relative, missing on disk, or
    belong to an unsaved document are returned unchanged.
    """
    src = Path(value)
    if tab.path is None or not src.is_absolute() or not src.is_file():
        return value
    figures = tab.path.parent / "figures"
    figures.mkdir(parents=True, exist_ok=True)
    dst = figures / src.name
    if src.resolve() != dst.resolve() and not dst.exists():
        shutil.copy2(str(src), str(dst))
    return f"figures/{dst.name}"


class EditorWindowMixin(_Base):
    """Tabs, templates, assistant and close handling of an editor window."""

    #: The application's name, as the template store and titles know it.
    _app_name: ClassVar[str]
    #: Lower-case suffixes the window opens, dropped files included.
    _extensions: ClassVar[Collection[str]]
    #: The application's translation module (``tr``, ``current_language``).
    _i18n: ClassVar[Any]

    if TYPE_CHECKING:
        _tab_class: type[Any]
        tabs: QTabWidget
        _toolbar_buttons: list[Any]
        _exports_in_flight: int
        act_autosave: QAction
        _autosave_timer: Any
        _settings: Any
        _tr_actions: dict[QAction, str]
        _tr_menus: dict[QMenu, str]
        heading_actions: list[QAction]
        act_no_heading: QAction
        act_bold: QAction
        act_italic: QAction
        act_inline_code: QAction
        act_link: QAction
        view_modes: ViewModes
        templates_menu: QMenu
        act_save_template: QAction
        apply_template_menu: QMenu
        delete_template_menu: QMenu

        def _current_tab(self) -> Any: ...
        def _create_tab(self) -> Any: ...
        def _save_current(self) -> bool: ...
        def _guide_context(self) -> dict[str, object]: ...
        def _open_welcome_tab(self) -> None: ...
        def _save_template(self) -> None: ...
        def _apply_template(self, name: str) -> None: ...
        def open_path(self, path: Path) -> None: ...
        def _manual_text(self, filename: str) -> str: ...

    # ------------------------------------------------------------------
    # actions and menus
    # ------------------------------------------------------------------
    def _on_active_tab(self, fn_name: str, *args: object) -> None:
        """Forward an action to the active tab if there is one."""
        tab = self._current_tab()
        if tab is None:
            return
        getattr(tab, fn_name)(*args)

    def _build_format_actions(self) -> None:
        """Create text-formatting actions (headings, bold/italic, ...)."""
        self.heading_actions = []
        for level in HEADING_LEVELS:
            act = QAction(
                self._i18n.tr("Heading {level}").format(level=level),
                self,
            )
            act.setShortcut(QKeySequence(f"Ctrl+{level}"))
            act.triggered.connect(
                lambda checked=False, lv=level: self._on_active_tab(
                    "set_heading_level", lv
                )
            )
            self.heading_actions.append(act)

        self.act_no_heading = QAction("Remove heading", self)
        self.act_no_heading.setShortcut(QKeySequence("Ctrl+0"))
        self.act_no_heading.triggered.connect(
            lambda: self._on_active_tab("set_heading_level", 0)
        )
        self.act_bold = self._format_action("Bold", "Ctrl+B", "toggle_bold")
        self.act_italic = self._format_action(
            "Italic", "Ctrl+I", "toggle_italic"
        )
        self.act_inline_code = self._format_action(
            "Inline code", "Ctrl+E", "toggle_inline_code"
        )
        self.act_link = self._format_action("Link...", "Ctrl+K", "insert_link")

    def _format_action(self, text: str, shortcut: str, method: str) -> QAction:
        """Return an action that runs ``method`` on the active tab."""
        act = QAction(text, self)
        act.setShortcut(QKeySequence(shortcut))
        act.triggered.connect(lambda: self._on_active_tab(method))
        return act

    def _build_view_modes(self, bar: QToolBar) -> None:
        """Put the view modes on ``bar`` and apply them to every tab.

        Call it once the tab widget exists. The application then guards what
        edits the text with ``self.view_modes.guard_menus`` and ``guard``.
        """
        self.view_modes = ViewModes(
            self._app_name, self._i18n.current_language, self
        )
        self.view_modes.add_to(bar)
        self.tabs.currentChanged.connect(lambda _i: self._follow_view_mode())
        self._follow_view_mode()

    def _follow_view_mode(self) -> None:
        """Apply the view mode to the editor and preview of the active tab."""
        tab = self._current_tab()
        if tab is not None:
            self.view_modes.attach(tab.editor, tab.view)

    def _add_dropdown(self, bar: QToolBar, text: str, menu: QMenu) -> None:
        """Add a popup-style QToolButton to ``bar`` that opens ``menu``."""
        btn = QToolButton(self)
        btn.setText(self._i18n.tr(text))
        btn.setMenu(menu)
        btn.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        bar.addWidget(btn)
        self._toolbar_buttons.append((btn, text))

    def _capture_i18n(self) -> None:
        """Snapshot the English text of every stable action/menu.

        The map drives ``_retranslate_ui``, so the source text stays the
        translation key even after the label has been switched to Spanish.
        """
        self._tr_actions = {}
        self._tr_menus = {}
        for obj in vars(self).values():
            if isinstance(obj, QAction):
                if obj.text():
                    self._tr_actions[obj] = obj.text()
            elif isinstance(obj, QMenu):
                if obj.title():
                    self._tr_menus[obj] = obj.title()
            elif isinstance(obj, QActionGroup):
                for act in obj.actions():
                    if act.text():
                        self._tr_actions[act] = act.text()
            elif isinstance(obj, list):
                for act in obj:
                    if isinstance(act, QAction) and act.text():
                        self._tr_actions[act] = act.text()
            elif isinstance(obj, dict):
                for act in obj.values():
                    if isinstance(act, QAction) and act.text():
                        self._tr_actions[act] = act.text()

    # ------------------------------------------------------------------
    # templates
    # ------------------------------------------------------------------
    def _build_templates_menu(self) -> None:
        """Build the Templates dropdown (save / apply / delete)."""
        self.templates_menu = QMenu("&Templates", self)
        self.act_save_template = QAction(
            "Save current settings as template…", self
        )
        self.act_save_template.triggered.connect(self._save_template)
        self.apply_template_menu = QMenu("Apply template", self)
        self.delete_template_menu = QMenu("Delete template", self)
        self.templates_menu.addAction(self.act_save_template)
        self.templates_menu.addSeparator()
        self.templates_menu.addMenu(self.apply_template_menu)
        self.templates_menu.addMenu(self.delete_template_menu)
        # Rebuild the dynamic submenus right before they are shown so newly
        # saved templates appear without restarting the app.
        self.apply_template_menu.aboutToShow.connect(
            self._populate_apply_template_menu
        )
        self.delete_template_menu.aboutToShow.connect(
            self._populate_delete_template_menu
        )

    def _populate_apply_template_menu(self) -> None:
        """Rebuild the Apply-template submenu from disk."""
        self._fill_template_menu(
            self.apply_template_menu, self._apply_template
        )

    def _populate_delete_template_menu(self) -> None:
        """Rebuild the Delete-template submenu from disk."""
        self._fill_template_menu(
            self.delete_template_menu, self._delete_template
        )

    def _fill_template_menu(self, menu: QMenu, handler: Any) -> None:
        """List the saved templates in ``menu``; ``handler`` gets the name."""
        menu.clear()
        names = list_templates(self._app_name)
        if not names:
            placeholder = menu.addAction("(no templates saved)")
            placeholder.setEnabled(False)
            return
        for name in names:
            act = menu.addAction(name)
            act.triggered.connect(
                lambda _checked=False, n=name: handler(n)
            )

    def _delete_template(self, name: str) -> None:
        """Delete a saved template after confirmation."""
        tr = self._i18n.tr
        choice = QMessageBox.question(
            self,
            tr("Delete template"),
            tr("Delete template '{name}'?").format(name=name),
            QMessageBox.StandardButton.Yes | QMessageBox.StandardButton.No,
            QMessageBox.StandardButton.No,
        )
        if choice != QMessageBox.StandardButton.Yes:
            return
        delete_template(self._app_name, name)
        self.statusBar().showMessage(
            tr("Deleted template: {name}").format(name=name), _STATUS_MS
        )

    # ------------------------------------------------------------------
    # tabs and documents
    # ------------------------------------------------------------------
    _localize_asset = staticmethod(localize_asset)

    def _open_document(self, path: Path) -> Any | None:
        """Open ``path`` in a tab; return that tab, or ``None``.

        A ``.zepy`` package opens the Markdown inside it. A path already
        open in some tab focuses that tab (and returns ``None``); the
        welcome / untitled empty tab is reused. ``None`` also means the
        file could not be opened, after telling the person why.
        """
        tr = self._i18n.tr
        if path.suffix.lower() == ".zepy":
            try:
                path = zepy.first_markdown(path)
            except (OSError, ValueError) as exc:
                QMessageBox.warning(self, self._app_name, str(exc))
                return None
        if not path.is_file():
            QMessageBox.warning(
                self,
                self._app_name,
                tr("Not a file:\n{path}").format(path=path),
            )
            return None
        path = path.resolve()
        for i in range(self.tabs.count()):
            existing: Any = self.tabs.widget(i)
            if (
                isinstance(existing, self._tab_class)
                and existing.path is not None
                and existing.path.resolve() == path
            ):
                self.tabs.setCurrentIndex(i)
                return None
        target = self._current_tab()
        if (
            target is None
            or target.path is not None
            or target.dirty
            or target.text().strip()
        ):
            target = self._create_tab()
        target.load_file(path)
        self._refresh_tab_title(target)
        return target

    def _open_manual(self, filename: str) -> None:
        """Open a bundled manual (Help menu) in its single tab."""
        tr = self._i18n.tr
        try:
            text = self._manual_text(filename)
        except OSError:
            QMessageBox.warning(
                self,
                tr("Manual unavailable"),
                tr("Could not load the bundled manual '{filename}'.").format(
                    filename=filename
                ),
            )
            return
        existing = getattr(self, "_manual_tab", None)
        if existing is not None and self.tabs.indexOf(existing) >= 0:
            if not getattr(existing, "_dirty", False):
                existing.set_initial_text(text, path=None)
            self.tabs.setCurrentWidget(existing)
            return
        tab = self._create_tab()
        tab.set_initial_text(text, path=None)
        self._manual_tab = tab

    def _refresh_tab_title(self, tab: Any) -> None:
        """Update the tab label and window title for ``tab``."""
        index = self.tabs.indexOf(tab)
        if index < 0:
            return
        self.tabs.setTabText(index, tab.title())
        if tab.path is not None:
            self.tabs.setTabToolTip(index, str(tab.path))
        if tab is self._current_tab():
            self._update_window_title()

    def _update_window_title(self) -> None:
        """Reflect the current tab's title in the main window."""
        tab = self._current_tab()
        if tab is None:
            self.setWindowTitle(self._app_name)
            return
        self.setWindowTitle(f"{self._app_name} — {tab.title()}")
        if tab.path is not None:
            self.statusBar().showMessage(str(tab.path))
        else:
            self.statusBar().clearMessage()

    def _confirm_close(self, tab: Any) -> bool:
        """Prompt how to handle a dirty tab. Returns False to abort."""
        if not tab.dirty:
            return True
        tr = self._i18n.tr
        name = tab.path.name if tab.path is not None else "untitled.md"
        choice = QMessageBox.question(
            self,
            tr("Unsaved changes"),
            tr("'{name}' has unsaved changes. Save before closing?").format(
                name=name
            ),
            QMessageBox.StandardButton.Save
            | QMessageBox.StandardButton.Discard
            | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Save,
        )
        if choice == QMessageBox.StandardButton.Save:
            self.tabs.setCurrentWidget(tab)
            return self._save_current()
        return choice == QMessageBox.StandardButton.Discard

    def _close_tab_at(self, index: int) -> None:
        """Handle the close button on a specific tab."""
        widget: Any = self.tabs.widget(index)
        if not isinstance(widget, self._tab_class):
            return
        if not self._confirm_close(widget):
            return
        self.tabs.removeTab(index)
        widget.cleanup_preview_tmp()
        widget.deleteLater()
        if self.tabs.count() == 0:
            self._open_welcome_tab()

    def closeEvent(self, event: Any) -> None:  # noqa: N802
        """Prompt to save every dirty tab, then release the previews."""
        for i in range(self.tabs.count()):
            widget: Any = self.tabs.widget(i)
            if isinstance(widget, self._tab_class) and not (
                self._confirm_close(widget)
            ):
                event.ignore()
                return
        # The window is going away: every tab hands its preview directory
        # back while the web engine is still alive to release the file.
        for i in range(self.tabs.count()):
            widget: Any = self.tabs.widget(i)
            if isinstance(widget, self._tab_class):
                widget.cleanup_preview_tmp()
        event.accept()

    def dropEvent(self, event: Any) -> None:  # noqa: N802
        """Open every dropped document of a supported type in its own tab."""
        for url in event.mimeData().urls():
            path = Path(url.toLocalFile())
            if path.suffix.lower() in self._extensions:
                self.open_path(path)

    # ------------------------------------------------------------------
    # autosave
    # ------------------------------------------------------------------
    def _toggle_autosave(self, checked: bool) -> None:
        """Persist the autosave choice and start or stop its timer."""
        self._settings.setValue("autosave", "true" if checked else "false")
        if checked:
            self._autosave_timer.start()
        else:
            self._autosave_timer.stop()

    def _autosave_current(self) -> None:
        """Write the current tab when autosave is on and it is safe.

        Goes through ``tab.save()`` and never ``_save_current``: a buffer
        without a path returns ``False`` and nothing happens, whereas the
        manual path falls back to a modal Save As dialog that would
        interrupt the person typing.
        """
        if not self.act_autosave.isChecked():
            return
        if self._exports_in_flight > 0:
            return
        tab = self._current_tab()
        if tab is None or not tab.dirty:
            return
        if not tab.save():
            return
        self._refresh_tab_title(tab)
        self.statusBar().showMessage(
            self._i18n.tr("Autosaved: {path}").format(path=str(tab.path)),
            _STATUS_MS,
        )

    # ------------------------------------------------------------------
    # assistant
    # ------------------------------------------------------------------
    def _assistant_apply(self, text: str) -> bool:
        """Replace the selection, or insert at the caret, with the proposal."""
        tab = self._current_tab()
        if tab is None or tab.editor.isReadOnly():
            return False
        cursor = tab.editor.textCursor()
        cursor.insertText(text)
        tab.editor.setTextCursor(cursor)
        tab.editor.setFocus()
        return True

    def _assistant_context(self) -> dict[str, object]:
        """Return the active document context for the assistant."""
        guide = self._guide_context()
        language = self._i18n.current_language()
        tab = self._current_tab()
        if tab is None:
            return {
                "title": "",
                "document": "",
                "selection": "",
                "language": language,
                **guide,
            }
        cursor = tab.editor.textCursor()
        return {
            "title": tab.title(),
            "document": tab.editor.toPlainText(),
            "selection": cursor.selectedText().replace(" ", "\n"),
            "language": language,
            "notes": str(tab.path) if tab.path is not None else "",
            **guide,
        }
