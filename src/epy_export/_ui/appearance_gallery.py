"""A grid of thumbnails that chooses an identity or a page format.

One widget serves both axes: an icon-mode list whose items are the
miniature pages of :mod:`epy_export._ui._thumbnails`, each with its
localized name underneath. Arrow keys, Home and End move through it and
Enter or a double click activates; the chosen id is emitted, never the
display name. A text-only combo box is not an appearance chooser: what a
document will look like is seen, not read.

Qt loads here, so whatever imports this module must have called
:func:`epy_export.pin_system_icu` first.
"""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from epy_export._core._styles import _appearance as _look
from epy_export._core._styles._appearance import (
    AXES,
    AppearanceError,
    CustomTile,
    IdentityUnavailableError,
)
from epy_export._ui._thumbnails import (
    FORMAT_THUMBNAIL,
    IDENTITY_THUMBNAIL,
    custom_thumbnail,
    format_thumbnail,
    identity_thumbnail,
)

__all__ = ["AppearanceGallery"]

ID_ROLE = int(Qt.ItemDataRole.UserRole)
SPACING = 12
_UNAVAILABLE = {"en": "unavailable", "es": "no disponible"}

_IDS: dict[str, Callable[[], tuple[str, ...]]] = {
    "identity": _look.identity_ids,
    "format": _look.format_ids,
}
_DEFAULT_SIZE = {"identity": IDENTITY_THUMBNAIL, "format": FORMAT_THUMBNAIL}
_THUMBNAILS: dict[str, Callable[[str, QSize], QPixmap]] = {
    "identity": identity_thumbnail,
    "format": format_thumbnail,
}


class AppearanceGallery(QListWidget):
    """Thumbnails of every identity (or page format), one choice at a time.

    Signals:
        chosen: Emitted with the id whenever the current item changes.
        activated_id: Emitted with the id on Enter or a double click.
    """

    chosen = Signal(str)
    activated_id = Signal(str)

    def __init__(
        self,
        axis: str,
        *,
        language: str = "es",
        size: QSize | None = None,
        current_id: str | None = None,
        labels: Mapping[str, str] | None = None,
        custom: Sequence[CustomTile] = (),
        ids: Sequence[str] | None = None,
        parent: QWidget | None = None,
    ) -> None:
        """Build the grid for ``axis`` and select ``current_id`` if given.

        Args:
            axis: ``"identity"`` or ``"format"``.
            language: ``"es"`` or ``"en"``, for the names under the pages.
            size: Thumbnail size; the axis's default when omitted.
            current_id: The id to select first; the first item otherwise.
            labels: Text to show under a tile INSTEAD of its published
                name, by id. The caller declares it: an application whose
                ``report`` page means its own standard page says so here.
            custom: User-made identities (``axis="identity"`` only), shown
                after the published ones; their ids are emitted as is.
            ids: The published ids to show, shown in catalogue order
                whatever the order given; ``None`` shows them all. A book
                app passes the formats it can apply. Custom tiles are not
                filtered by it.
            parent: Optional Qt parent.

        Raises:
            AppearanceError: On an unknown axis, language or id, an empty
                ``ids``, an id of ``ids`` outside the catalogue, a
                ``current_id`` outside ``ids``, a label for an id the
                gallery does not show, or a custom tile on the format
                axis or under a published id.
        """
        super().__init__(parent)
        if axis not in AXES:
            raise AppearanceError(
                f"unknown axis {axis!r}; axes are {list(AXES)}"
            )
        self._axis = axis
        thumb = size or _DEFAULT_SIZE[axis]
        self.setViewMode(QListWidget.ViewMode.IconMode)
        self.setIconSize(thumb)
        self.setResizeMode(QListWidget.ResizeMode.Adjust)
        self.setMovement(QListWidget.Movement.Static)
        self.setSpacing(SPACING)
        self.setWordWrap(True)
        self.setUniformItemSizes(True)
        self.setSelectionMode(QListWidget.SelectionMode.SingleSelection)
        catalogue = _IDS[axis]()
        published = self._filtered(axis, catalogue, ids, current_id, custom)
        tiles = {tile.tile_id: tile for tile in custom}
        if custom and axis != "identity":
            raise AppearanceError(
                "custom tiles belong to the identity axis, not "
                f"{axis!r}"
            )
        clash = sorted(set(tiles) & set(published))
        if clash:
            raise AppearanceError(
                f"custom tile {clash[0]!r} has the id of a published {axis}"
            )
        renamed = dict(labels or {})
        stray = sorted(set(renamed) - set(published) - set(tiles))
        if stray:
            raise AppearanceError(
                f"label for {stray[0]!r}, which the gallery does not show"
            )
        for item_id in published:
            self._add_drawn(
                item_id,
                renamed.get(item_id, _look.label(axis, item_id, language)),
                lambda item_id=item_id: _THUMBNAILS[axis](item_id, thumb),
                thumb,
                language,
            )
        for tile in custom:
            self._add_drawn(
                tile.tile_id,
                renamed.get(tile.tile_id, tile.label),
                lambda tile=tile: custom_thumbnail(tile, thumb),
                thumb,
                language,
            )
        enabled = Qt.ItemFlag.ItemIsEnabled
        self.setCurrentRow(
            next(
                (
                    row
                    for row in range(self.count())
                    if self.item(row).flags() & enabled
                ),
                0,
            )
        )
        if current_id is not None:
            self.set_current_id(current_id)
        self.currentItemChanged.connect(self._emit_chosen)
        self.itemActivated.connect(self._emit_activated)

    @staticmethod
    def _filtered(
        axis: str,
        catalogue: tuple[str, ...],
        ids: Sequence[str] | None,
        current_id: str | None,
        custom: Sequence[CustomTile],
    ) -> tuple[str, ...]:
        if ids is None:
            return catalogue
        if not ids:
            raise AppearanceError(
                f"ids is empty; name the {axis} ids to show or pass None"
            )
        unknown = [item for item in ids if item not in catalogue]
        if unknown:
            raise AppearanceError(
                f"ids names {unknown[0]!r}, which is not a {axis} of the "
                f"catalogue {list(catalogue)}"
            )
        shown = tuple(item for item in catalogue if item in ids)
        known = {tile.tile_id for tile in custom}
        if current_id is not None and current_id not in {*shown, *known}:
            raise AppearanceError(
                f"current_id {current_id!r} is outside ids {list(shown)}"
            )
        return shown

    def _add_drawn(
        self,
        item_id: str,
        text: str,
        draw: Callable[[], QPixmap],
        size: QSize,
        language: str,
    ) -> None:
        """Add one tile; one that cannot be drawn is shown disabled.

        The disabled tile says so under its name and its tooltip names what
        is missing, so one absent font does not take the gallery down.
        """
        try:
            icon = QIcon(draw())
        except IdentityUnavailableError as exc:
            blank = QPixmap(size)
            blank.fill(Qt.GlobalColor.lightGray)
            self._add(
                item_id, f"{text}\n({_UNAVAILABLE[language]})", QIcon(blank)
            )
            item = self.item(self.count() - 1)
            item.setFlags(item.flags() & ~Qt.ItemFlag.ItemIsEnabled)
            item.setToolTip(str(exc))
            return
        self._add(item_id, text, icon)

    def _add(self, item_id: str, text: str, icon: QIcon) -> None:
        item = QListWidgetItem(text)
        item.setIcon(icon)
        item.setData(ID_ROLE, item_id)
        item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
        self.addItem(item)

    @property
    def axis(self) -> str:
        """The axis this gallery chooses on."""
        return self._axis

    def ids(self) -> tuple[str, ...]:
        """Return the ids shown, in display order."""
        return tuple(
            str(self.item(row).data(ID_ROLE)) for row in range(self.count())
        )

    def current_id(self) -> str:
        """Return the id of the selected item."""
        return str(self.currentItem().data(ID_ROLE))

    def set_current_id(self, item_id: str) -> None:
        """Select ``item_id``.

        Raises:
            AppearanceError: Naming the id the gallery does not show.
        """
        shown = self.ids()
        if item_id not in shown:
            raise AppearanceError(
                f"unknown {self._axis} {item_id!r}; the gallery shows "
                f"{list(shown)}"
            )
        self.setCurrentRow(shown.index(item_id))

    def _emit_chosen(self, current: QListWidgetItem | None) -> None:
        if current is not None:
            self.chosen.emit(str(current.data(ID_ROLE)))

    def _emit_activated(self, item: QListWidgetItem) -> None:
        self.activated_id.emit(str(item.data(ID_ROLE)))
