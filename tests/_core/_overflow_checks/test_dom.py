"""The DOM guard, on answers given by hand and in the real web engine."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from epy_export.epy_suite_connect import (
    LayoutOverflowError,
    dom_overflow_script,
    find_dom_overflows,
    require_dom_fits,
)


def _answer(pages: int, found: list[dict[str, object]]) -> str:
    return json.dumps({"pages": pages, "found": found})


def test_script_carries_the_selector() -> None:
    assert '".slide"' in dom_overflow_script(".slide")


def test_findings_are_converted_to_millimetres() -> None:
    item = {"page": 2, "kind": "p", "excerpt": "x", "edge": "right"}
    answer = _answer(3, [{**item, "excess": 96.0}])
    (found,) = find_dom_overflows(lambda _: answer, ".slide")
    assert (found.page, found.kind, found.edge) == (2, "p", "right")
    assert found.excess_mm == pytest.approx(25.4)
    with pytest.raises(LayoutOverflowError, match="deck"):
        require_dom_fits(lambda _: answer, ".slide", source="deck")


def test_a_clean_answer_passes() -> None:
    require_dom_fits(lambda _: _answer(1, []), ".slide", source="deck")


@pytest.mark.parametrize("answer", [None, _answer(0, [])])
def test_a_check_of_nothing_is_refused(answer: object) -> None:
    with pytest.raises(RuntimeError):
        find_dom_overflows(lambda _: answer, ".slide")


@pytest.mark.slow
def test_the_web_engine_reports_clipped_and_wide_content(
    tmp_path: Path,
) -> None:
    from PySide6.QtCore import QUrl
    from PySide6.QtWebEngineCore import QWebEnginePage

    from epy_export.epy_suite_connect import (
        application,
        eval_js,
        release_view,
        wait_until,
    )

    token = "a" * 200
    html = (
        "<style>.page{width:300px;height:400px}"
        "pre{overflow:auto;white-space:pre}</style>"
        "<div class='page'><p>short</p></div>"
        f"<div class='page'><p>{token}</p></div>"
        f"<div class='page'><pre>{token}</pre></div>"
        "<div class='page'><div style='width:500px;height:10px'></div></div>"
        "<div class='page'><img style='display:block;width:100%;height:9px'>"
        "</div>"
    )
    source = tmp_path / "boxes.html"
    source.write_text(html, encoding="utf-8")
    app = application()
    page = QWebEnginePage()
    loaded: list[bool] = []
    page.loadFinished.connect(loaded.append)
    page.load(QUrl.fromLocalFile(str(source)))
    try:
        assert wait_until(app, lambda: bool(loaded), timeout_ms=60000)
        found = find_dom_overflows(
            lambda script: eval_js(app, page, script), ".page"
        )
    finally:
        release_view(page)
    assert [(o.page, o.edge) for o in found] == [
        (2, "right"),
        (3, "right"),
        (4, "right"),
    ]
