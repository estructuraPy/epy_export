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

from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, Signal
from PySide6.QtGui import QIcon, QPixmap
from PySide6.QtWidgets import QListWidget, QListWidgetItem, QWidget

from epy_export._core._style import _appearance as _look
from epy_export._core._style._appearance import AXES, AppearanceError
from epy_export._ui._thumbnails import (
    FORMAT_THUMBNAIL,
    IDENTITY_THUMBNAIL,
    format_thumbnail,
    identity_thumbnail,
)

__all__ = ["AppearanceGallery"]

ID_ROLE = int(Qt.ItemDataRole.UserRole)
SPACING = 12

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
        parent: QWidget | None = None,
    ) -> None:
        """Build the grid for ``axis`` and select ``current_id`` if given.

        Args:
            axis: ``"identity"`` or ``"format"``.
            language: ``"es"`` or ``"en"``, for the names under the pages.
            size: Thumbnail size; the axis's default when omitted.
            current_id: The id to select first; the first item otherwise.
            parent: Optional Qt parent.

        Raises:
            AppearanceError: On an unknown axis, language or id.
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
        for item_id in _IDS[axis]():
            item = QListWidgetItem(_look.label(axis, item_id, language))
            item.setIcon(QIcon(_THUMBNAILS[axis](item_id, thumb)))
            item.setData(ID_ROLE, item_id)
            item.setTextAlignment(Qt.AlignmentFlag.AlignHCenter)
            self.addItem(item)
        self.setCurrentRow(0)
        if current_id is not None:
            self.set_current_id(current_id)
        self.currentItemChanged.connect(self._emit_chosen)
        self.itemActivated.connect(self._emit_activated)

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
