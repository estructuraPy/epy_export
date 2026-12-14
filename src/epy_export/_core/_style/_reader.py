"""A layout read by dotted path, recording every leaf it hands out.

The recording is the engine's own registry of consumed paths (REQ-X4): a
test compares what a translation actually read with what the registry
file says it consumes, so a key can be neither read unannounced nor
announced and ignored. A key that is absent is refused by its path.
"""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any, TypeVar

from epy_export._core._style._css import role_var
from epy_export._core._style._door import layout_error

__all__ = ["StyleReader"]

_ABSENT = object()
_T = TypeVar("_T")


class StyleReader:
    """Read-only access to one layout (or composed style) by dotted path.

    Attributes:
        layout_id: The id of the style, for messages.
    """

    def __init__(self, style: Mapping[str, Any]) -> None:
        """Wrap ``style``, which must carry its own ``layout_id``."""
        self._style = style
        layout_id = style.get("layout_id")
        if not isinstance(layout_id, str) or not layout_id:
            raise layout_error(
                "layout '<unnamed>': layout_id: required key is missing"
            )
        self.layout_id = layout_id
        self._paths: set[str] = set()

    @property
    def paths(self) -> frozenset[str]:
        """The leaf paths handed out so far."""
        return frozenset(self._paths)

    def _find(self, path: str) -> Any:
        node: Any = self._style
        for part in path.split("."):
            if not isinstance(node, Mapping) or part not in node:
                return _ABSENT
            node = node[part]
        return node

    def get(self, path: str) -> Any:
        """Return the value at ``path``, or raise naming the path.

        A mapping is returned without being recorded: only the leaves a
        caller reads count as consumed.
        """
        value = self._find(path)
        if value is _ABSENT:
            raise layout_error(
                f"layout {self.layout_id!r}: {path}: required key is missing"
            )
        if not isinstance(value, Mapping):
            self._paths.add(path)
        return value

    def maybe(self, path: str) -> Any:
        """Return the value at ``path``, or ``None`` when it is absent."""
        value = self._find(path)
        if value is _ABSENT:
            return None
        if not isinstance(value, Mapping):
            self._paths.add(path)
        return value

    def children(self, path: str) -> tuple[str, ...]:
        """Return the keys of the mapping at ``path``, in layout order."""
        value = self.get(path)
        if not isinstance(value, Mapping):
            raise layout_error(
                f"layout {self.layout_id!r}: {path}: expected an object"
            )
        return tuple(value)

    def choice(self, path: str, allowed: Mapping[str, _T]) -> _T:
        """Return ``allowed[value]`` for the string at ``path``.

        Raises:
            LayoutError: Naming the path and the values that are accepted,
                when the key is missing or its value is not one of them.
        """
        value = self.get(path)
        if not isinstance(value, str) or value not in allowed:
            raise layout_error(
                f"layout {self.layout_id!r}: {path}: {value!r} is not one "
                f"of {sorted(allowed)}"
            )
        return allowed[value]

    def boolean(self, path: str) -> bool:
        """Return the boolean at ``path``, or raise naming the path."""
        value = self.get(path)
        if not isinstance(value, bool):
            raise layout_error(
                f"layout {self.layout_id!r}: {path}: expected true or "
                f"false, got {value!r}"
            )
        return value

    def number(self, path: str) -> float:
        """Return the number at ``path``, or raise naming the path."""
        value = self.get(path)
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            raise layout_error(
                f"layout {self.layout_id!r}: {path}: expected a number, "
                f"got {value!r}"
            )
        return float(value)

    def palette_var(self, role: str) -> str:
        """Return the variable of palette ``role``, refusing a missing one."""
        self.get(f"palette.{role}")
        return role_var(role)

    def role_at(self, path: str) -> str:
        """Return the variable of the palette role named at ``path``."""
        return self.palette_var(self.get(path))
