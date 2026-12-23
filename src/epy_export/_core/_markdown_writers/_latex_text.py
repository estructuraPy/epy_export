"""LaTeX text helpers: escaping and length conversion."""

from __future__ import annotations

import re

__all__ = ["escape", "escape_url", "image_options"]

_SPECIAL = {
    "\\": r"\textbackslash{}",
    "{": r"\{",
    "}": r"\}",
    "$": r"\$",
    "&": r"\&",
    "#": r"\#",
    "^": r"\^{}",
    "_": r"\_",
    "%": r"\%",
    "~": r"\textasciitilde{}",
    "<": r"\textless{}",
    ">": r"\textgreater{}",
    "|": r"\textbar{}",
    " ": "~",
    "—": "---",
    "–": "--",
    "…": r"\ldots{}",
    "“": "``",
    "”": "''",
    "‘": "`",
    "’": "'",
}
_SIZE = re.compile(r"^(\d+(?:\.\d+)?)(px|%|cm|mm|in|pt)?$")
_PIXELS_PER_INCH = 96


def escape(text: str) -> str:
    """Return ``text`` with every LaTeX special character neutralised."""
    return "".join(_SPECIAL.get(char, char) for char in text)


def escape_url(url: str) -> str:
    r"""Return ``url`` escaped for the argument of ``\href``."""
    return url.replace("%", r"\%").replace("#", r"\#")


def _length(name: str, value: str) -> str:
    """Return one ``name=length`` option, or ``""`` for an unknown size."""
    found = _SIZE.match(value.strip())
    if found is None:
        return ""
    number = float(found.group(1))
    unit = found.group(2) or "px"
    if unit == "%":
        axis = r"\linewidth" if name == "width" else r"\textheight"
        return f"{name}={number / 100:g}{axis}"
    if unit == "px":
        return f"{name}={number / _PIXELS_PER_INCH:.4g}in"
    return f"{name}={number:g}{unit}"


def image_options(width: str | None, height: str | None) -> str:
    r"""Return the ``\includegraphics`` options of an image.

    Without a declared size the image is scaled down to fit the line and
    the page, keeping its aspect ratio.
    """
    options = [
        item
        for item in (
            _length("width", width) if width else "",
            _length("height", height) if height else "",
        )
        if item
    ]
    if not options:
        return r"width=\linewidth,height=\textheight,keepaspectratio"
    return ",".join(options)
