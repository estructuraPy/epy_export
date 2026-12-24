"""One organisation name for every application's settings.

Two spellings of the organisation put the five applications' settings
in two registry trees: the Studio selector read one and three editors
wrote the other, so the language a person had already chosen was never
found. These pin the constant the family now shares.
"""

from __future__ import annotations

from epy_export import ORGANIZATION
from epy_export._core import _identities as _identity


def test_organization_carries_the_accent() -> None:
    # The three editors' settings already live under the accented
    # spelling; a constant without it would move their themes, languages
    # and autosave choice into an empty tree on the next start.
    assert ORGANIZATION == "ANM Ingeniería"
    assert ORGANIZATION is _identity.ORGANIZATION
