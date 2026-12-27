"""The DOM guard, on answers given by hand and in the real web engine."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from epy_export.epy_suite_connect import (
    LayoutOverflowError,
    dom_fit_script,
    dom_overflow_script,
    find_dom_overflows,
    fit_dom_elements,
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
        await_js,
        release_view,
        wait_until,
    )

    token = "a" * 200
    html = (
        "<style>.page{width:300px;height:400px}"
        "pre{overflow:auto;white-space:pre}</style>"
        "<div class='page'><p>short</p>"
        # Paints nothing: a wrapper is judged by what it holds.
        "<div style='width:500px;height:10px'></div></div>"
        f"<div class='page'><p>{token}</p></div>"
        f"<div class='page'><pre>{token}</pre></div>"
        "<div class='page'>"
        "<div style='width:500px;height:10px;background:#000'></div></div>"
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
        assert wait_until(app, lambda: bool(loaded), timeout_ms=180000)
        found = find_dom_overflows(
            lambda script: await_js(app, page, script), ".page"
        )
    finally:
        release_view(page)
    assert [(o.page, o.edge) for o in found] == [
        (2, "right"),
        (3, "right"),
        (4, "right"),
    ]


def test_fit_reports_how_many_it_scaled() -> None:
    assert fit_dom_elements(lambda _: 2, ".slide", min_font_pt=6.0) == 2
    assert '".slide"' in dom_fit_script(".slide", 6.0)
    with pytest.raises(RuntimeError):
        fit_dom_elements(lambda _: None, ".slide", min_font_pt=6.0)


@pytest.mark.slow
def test_the_web_engine_scales_a_wide_table_down_to_the_floor(
    tmp_path: Path,
) -> None:
    from PySide6.QtCore import QUrl
    from PySide6.QtWebEngineCore import QWebEnginePage

    from epy_export.epy_suite_connect import (
        application,
        await_js,
        release_view,
        wait_until,
    )

    def table(width_em: int) -> str:
        return (
            "<div class='page'><table style='font-size:16px'><tr><td>"
            f"<div style='width:{width_em}em;height:4px'></div>"
            "</td></tr></table></div>"
        )

    source = tmp_path / "tables.html"
    source.write_text(
        "<style>.page{width:300px}</style>" + table(25) + table(90),
        encoding="utf-8",
    )
    app = application()
    page = QWebEnginePage()
    loaded: list[bool] = []
    page.loadFinished.connect(loaded.append)
    page.load(QUrl.fromLocalFile(str(source)))

    def run(script: str) -> object:
        return await_js(app, page, script)

    try:
        assert wait_until(app, lambda: bool(loaded), timeout_ms=180000)
        assert fit_dom_elements(run, ".page", min_font_pt=6.0) == 1
        found = find_dom_overflows(run, ".page")
    finally:
        release_view(page)
    assert [o.page for o in found] == [2]


@pytest.mark.slow
def test_a_long_document_is_fitted_whole_however_long_it_takes(
    tmp_path: Path,
) -> None:
    from PySide6.QtCore import QElapsedTimer, QUrl
    from PySide6.QtWebEngineCore import QWebEnginePage

    from epy_export.epy_suite_connect import (
        application,
        await_js,
        release_view,
        wait_until,
    )

    pages, floor_pt = 600, 6.0
    sheet = (
        "<div class='page'><table style='font-size:16px'><tr><td>"
        "<div style='width:25em;height:4px'></div>"
        "</td></tr></table></div>"
    )
    source = tmp_path / "long.html"
    source.write_text(
        "<style>.page{width:300px}</style>" + sheet * pages, encoding="utf-8"
    )
    app = application()
    page = QWebEnginePage()
    loaded: list[bool] = []
    page.loadFinished.connect(loaded.append)
    page.load(QUrl.fromLocalFile(str(source)))

    def run(script: str) -> object:
        return await_js(app, page, script)

    try:
        assert wait_until(app, lambda: bool(loaded), timeout_ms=180000)
        # A script busier than the 4000 ms a fixed budget once allowed.
        clock = QElapsedTimer()
        clock.start()
        assert run(
            "(function(){const t=Date.now();"
            "while(Date.now()-t<6000){}return 7;})()"
        ) == 7
        # Well past the old budget; the two clocks differ by a millisecond.
        assert clock.elapsed() > 4000
        assert fit_dom_elements(run, ".page", min_font_pt=floor_pt) == pages
        require_dom_fits(run, ".page", source="long")
    finally:
        release_view(page)


@pytest.mark.slow
def test_hanging_spaces_are_accepted_and_a_long_word_is_not(
    tmp_path: Path,
) -> None:
    from PySide6.QtCore import QUrl
    from PySide6.QtWebEngineCore import QWebEnginePage

    from epy_export.epy_suite_connect import (
        application,
        await_js,
        release_view,
        wait_until,
    )

    def code(*lines: str) -> str:
        body = "\n".join(
            f"<span id='cb1-{n}'><span class='va'>{line}</span></span>"
            for n, line in enumerate(lines, 1)
        )
        return f"<div class='page'><pre><code>{body}</code></pre></div>"

    source = tmp_path / "code.html"
    source.write_text(
        "<style>.page{width:300px;margin:0 0 9px}"
        "pre{margin:0;white-space:pre-wrap;font:16px monospace}</style>"
        # A comment aligned far to the right: the break falls in the
        # spaces, which hang past the column and draw nothing.
        + code("value = call()" + " " * 60 + "# note", "x" + " " * 90)
        # One identifier no line can hold, inside a highlighted line.
        + code("name = " + "long_identifier_" * 6),
        encoding="utf-8",
    )
    app = application()
    page = QWebEnginePage()
    loaded: list[bool] = []
    page.loadFinished.connect(loaded.append)
    page.load(QUrl.fromLocalFile(str(source)))
    try:
        assert wait_until(app, lambda: bool(loaded), timeout_ms=180000)
        found = find_dom_overflows(
            lambda script: await_js(app, page, script), ".page"
        )
    finally:
        release_view(page)
    assert [(o.page, o.edge) for o in found] == [(2, "right")]

