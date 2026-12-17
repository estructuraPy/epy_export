"""Where an app keeps its themes: one contract, the door's own as default.

``ThemeController`` and ``ThemeEditorDialog`` read and write themes only
through a :class:`ThemeStore`. The default, :class:`DoorThemeStore`, is the
suite's shared catalogue (bundled palettes plus the user's JSON themes). An
app that keeps its themes as its own payload (for example inside its
``.epyson`` files) passes its own store and gets the same menu, gallery and
editor with no editor of its own.
"""

from __future__ import annotations

from collections.abc import Collection
from typing import Any, Protocol, runtime_checkable

from . import _theme
from ._theme_style import ThemeError, UserTheme

__all__ = ["DefaultsOwner", "DoorThemeStore", "ThemeStore", "stored_palette"]


def stored_palette(stored: UserTheme | None, theme_id: str) -> dict[str, str]:
    """Return the eight colours of ``theme_id``.

    Args:
        stored: The stored user theme, or ``None`` for a bundled one.
        theme_id: The theme.

    Returns:
        A custom theme's own colours, or the bundled theme's.
    """
    if stored is not None:
        return dict(stored.palette)
    return dict(_theme.theme_palette(theme_id))


class ThemeStore(Protocol):
    """Everything the theme menu and editor need from a catalogue."""

    def ids(self) -> list[str]:
        """Return the theme ids the app offers, in menu order."""
        ...

    def fallback_id(self) -> str:
        """Return the theme used when a stored choice is no longer offered."""
        ...

    def display_name(self, theme_id: str) -> str:
        """Return the visible name of ``theme_id``."""
        ...

    def palette(self, theme_id: str) -> dict[str, str]:
        """Return the eight colours of ``theme_id``."""
        ...

    def document_layout(self, theme_id: str) -> str:
        """Return the document identity ``theme_id`` carries."""
        ...

    def is_custom(self, theme_id: str) -> bool:
        """Return whether ``theme_id`` is a user theme that may be edited."""
        ...

    def custom_ids(self) -> list[str]:
        """Return the ids of the user themes the app offers."""
        ...

    def stored(self, theme_id: str) -> UserTheme | None:
        """Return the stored user theme, or ``None`` for a bundled one."""
        ...

    def save(
        self,
        name: str,
        colors: dict[str, str],
        *,
        theme_id: str | None,
        document_layout: str,
        typography: dict[str, Any] | None,
        callouts: dict[str, dict[str, str]] | None,
    ) -> str:
        """Persist one user theme and return its id."""
        ...

    def delete(self, theme_id: str) -> None:
        """Delete one user theme."""
        ...


@runtime_checkable
class DefaultsOwner(Protocol):
    """Optional member of a store: defaults of its own beyond the theme.

    An app whose "set as default" must remember more than the theme (the
    default page format, for one) declares those settings keys here, so the
    controller's single entry covers them and the app keeps no entry of its
    own. A store without this member leaves only ``<key>_default`` stored.
    """

    def extra_defaults(self) -> dict[str, str]:
        """Return each settings key the store owns, with its current value."""
        ...


class DoorThemeStore:
    """The suite's shared catalogue, optionally narrowed to some ids.

    Args:
        ids: When given, only these themes are offered (a document-theme
            list that leaves out chrome-only palettes such as ``craft``);
            order is the catalogue's. ``None`` offers every theme.
    """

    def __init__(self, ids: Collection[str] | None = None) -> None:
        """Hold the filter; an id the catalogue lacks is refused when used."""
        self._only = None if ids is None else frozenset(ids)

    def ids(self) -> list[str]:
        """Return the offered ids, in the catalogue's order.

        Raises:
            ThemeError: Naming the ids of the filter the catalogue lacks.
        """
        every = _theme.names()
        if self._only is None:
            return every
        unknown = sorted(self._only - set(every))
        if unknown:
            raise ThemeError(
                f"unknown theme ids {unknown}; the themes are "
                f"{', '.join(every)}"
            )
        return [name for name in every if name in self._only]

    def fallback_id(self) -> str:
        """Return the default theme, or the first offered one."""
        offered = self.ids()
        if _theme.DEFAULT_THEME in offered:
            return _theme.DEFAULT_THEME
        return offered[0]

    def display_name(self, theme_id: str) -> str:
        """Return the visible name of ``theme_id``."""
        return _theme.display_name(theme_id)

    def palette(self, theme_id: str) -> dict[str, str]:
        """Return the eight colours of ``theme_id``."""
        return dict(_theme.palette(theme_id))

    def document_layout(self, theme_id: str) -> str:
        """Return the document identity ``theme_id`` carries."""
        return _theme.document_layout(theme_id)

    def is_custom(self, theme_id: str) -> bool:
        """Return whether ``theme_id`` is a user theme."""
        return _theme.is_user_theme(theme_id)

    def custom_ids(self) -> list[str]:
        """Return the offered user theme ids, sorted."""
        return sorted(set(self.ids()) & _theme.user_theme_ids())

    def stored(self, theme_id: str) -> UserTheme | None:
        """Return the stored user theme, or ``None`` for a bundled one."""
        return _theme.USER_STYLES.get(theme_id)

    def save(
        self,
        name: str,
        colors: dict[str, str],
        *,
        theme_id: str | None,
        document_layout: str,
        typography: dict[str, Any] | None,
        callouts: dict[str, dict[str, str]] | None,
    ) -> str:
        """Persist one user theme in the shared folder; return its id."""
        return _theme.save_user_theme(
            name,
            colors,
            theme_id=theme_id,
            document_layout=document_layout,
            typography=typography,
            callouts=callouts,
        )

    def delete(self, theme_id: str) -> None:
        """Delete one user theme from the shared folder."""
        _theme.delete_user_theme(theme_id)
