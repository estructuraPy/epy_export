"""The data behind the citation engine: styles and locale terms.

The fourteen bundled citation styles are declared as data in
``_config/_citations/markdown_citation_styles.epyson``; this module reads
that file once and hands out validated views of it. It never decides how
a style looks, it only refuses a style or a term the data does not
declare.
"""

from __future__ import annotations

import json
from collections.abc import Mapping
from functools import cache
from pathlib import Path
from typing import Any
from xml.etree import ElementTree

__all__ = ["StyleError", "StyleSet", "load_styles"]

_FILE = (
    Path(__file__).resolve().parents[2]
    / "_config"
    / "_citations"
    / "markdown_citation_styles.epyson"
)
_KINDS = {"numeric", "author-date", "author"}
_SHAPES = ("article", "book", "chapter", "misc")


class StyleError(ValueError):
    """A citation style or locale term the data does not declare."""


class StyleSet:
    """The declared citation styles, by short name.

    Attributes:
        default: The short name used when a document names no style.
    """

    def __init__(self, data: Mapping[str, Any]) -> None:
        """Wrap the parsed ``markdown_citation_styles`` catalog."""
        self._data = data
        self.default: str = data["default_style"]

    @property
    def names(self) -> tuple[str, ...]:
        """The short names of every declared style."""
        return tuple(self._data["styles"])

    def style(self, name: str) -> Mapping[str, Any]:
        """Return the declared style ``name``.

        Raises:
            StyleError: Naming the styles that are declared.
        """
        styles: Mapping[str, Any] = self._data["styles"]
        if name not in styles:
            raise StyleError(
                f"citation style {name!r} is not declared; "
                f"choose one of {sorted(styles)}"
            )
        style: Mapping[str, Any] = styles[name]
        if style["kind"] not in _KINDS:
            raise StyleError(
                f"citation style {name!r}: kind {style['kind']!r} is not "
                f"one of {sorted(_KINDS)}"
            )
        missing = [s for s in _SHAPES if s not in style]
        if missing:
            raise StyleError(
                f"citation style {name!r} declares no template for {missing}"
            )
        return style

    def resolve(self, csl: str | Path | None) -> str:
        """Return the declared style a ``csl`` value stands for.

        Args:
            csl: ``None`` (the default style), a declared short name, or
                the path of a ``.csl`` file. A file is reduced to the
                family it declares (``citation-format``); the declared
                style of that family writes the citations.

        Raises:
            StyleError: For a name that is not declared, or a file that
                is not a CSL style.
        """
        if csl is None:
            return self.default
        if (
            isinstance(csl, str)
            and csl.strip().lower() in self._data["styles"]
        ):
            return csl.strip().lower()
        path = Path(csl)
        if not path.is_file():
            raise StyleError(
                f"citation style {str(csl)!r} is neither a declared name "
                f"({sorted(self._data['styles'])}) nor a .csl file"
            )
        root = ElementTree.parse(path).getroot()
        namespace = root.tag.partition("}")[0] + "}"
        category = root.find(f".//{namespace}category[@citation-format]")
        if category is None:
            raise StyleError(f"{path.name} declares no citation-format")
        family = category.get("citation-format", "")
        families: Mapping[str, str] = self._data["family_styles"]
        if family not in families:
            raise StyleError(
                f"{path.name}: citation-format {family!r} is not one of "
                f"{sorted(families)}"
            )
        return families[family]

    def terms(self, lang: str) -> Mapping[str, Any]:
        """Return the locale terms for ``lang`` (``es`` or English)."""
        terms: Mapping[str, Mapping[str, Any]] = self._data["terms"]
        return terms.get(lang[:2].lower(), terms["en"])

    def kind_of(self, bibtex_kind: str) -> str:
        """Map a BibTeX entry type onto one of the four entry shapes."""
        kinds: Mapping[str, str] = self._data["entry_kinds"]
        return kinds.get(bibtex_kind, "misc")

    def field_names(self, role: str) -> tuple[str, ...]:
        """Return the BibTeX fields that can fill ``role``, in order."""
        fields: Mapping[str, list[str]] = self._data["fields"]
        return tuple(fields[role])


@cache
def load_styles() -> StyleSet:
    """Read the declared styles (once)."""
    return StyleSet(json.loads(_FILE.read_text(encoding="utf-8")))
