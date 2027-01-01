"""The one organisation name every application stores settings under.

``QSettings`` files what a program saves under an organisation and an
application name. Every application of the suite imports this constant, so
that a choice made in one (the language, the theme) is found by the others.
The name is the neutral name of the suite, never that of a company.
"""

from __future__ import annotations

ORGANIZATION = "ePy Suite"
"""Organisation segment of every application's settings scope."""

__all__ = ["ORGANIZATION"]
