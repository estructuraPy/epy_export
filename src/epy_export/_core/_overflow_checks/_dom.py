"""Find what crosses its page box in a laid-out HTML document.

A printed PDF cannot show what a web engine clipped away: a scroll box
drops the glyphs it hides. The same rule is therefore asked of the rendered
DOM, before printing and for documents that are delivered as HTML.
"""

from __future__ import annotations

import json
from collections.abc import Callable

from epy_export._core._overflow_checks._model import (
    LayoutOverflowError,
    Overflow,
)

__all__ = [
    "dom_fit_script",
    "dom_overflow_script",
    "find_dom_overflows",
    "fit_dom_elements",
    "require_dom_fits",
]

_MM_PER_PX = 25.4 / 96.0
_TOLERANCE_PX = 2.0
_PX_PER_PT = 96.0 / 72.0

_FIT_SCRIPT = r"""
(function (pageSelector, tolerance, floor) {
  var wide = 'mjx-container, .katex-display, .katex, table';
  var hiddenParts = 'mjx-assistive-mml, .katex-mathml';
  var scaled = 0;
  function block(node) {
    while (node.parentElement &&
        window.getComputedStyle(node).display.indexOf('inline') === 0) {
      node = node.parentElement;
    }
    return node;
  }
  document.querySelectorAll(pageSelector).forEach(function (page) {
    page.querySelectorAll(wide).forEach(function (element) {
      var host = block(element.parentElement);
      var style = window.getComputedStyle(host);
      var room = host.clientWidth - parseFloat(style.paddingLeft) -
          parseFloat(style.paddingRight);
      // A formula's assistive copy is clipped out of sight but still
      // counts in scrollWidth, so only its drawn children are measured.
      var need = element.matches('table') ?
          Math.max(element.offsetWidth, element.scrollWidth) :
          element.offsetWidth || 0;
      Array.prototype.forEach.call(element.children, function (child) {
        if (child.matches(hiddenParts)) { return; }
        need = Math.max(need, child.getBoundingClientRect().width);
      });
      if (room <= 0 || need - room <= tolerance) { return; }
      var size = parseFloat(window.getComputedStyle(element).fontSize) *
          room / need * 0.98;
      if (size < floor) { return; }
      element.style.fontSize = size + 'px';
      scaled += 1;
    });
  });
  return scaled;
})(__SELECTOR__, __TOLERANCE__, __FLOOR__)
"""

_SCRIPT = r"""
(function (pageSelector, tolerance) {
  var opaque = '.katex, mjx-container, svg, canvas, video, iframe, ' +
      '.plotly-graph-div';
  var hiddenParts = 'mjx-assistive-mml, .katex-mathml, script, style, ' +
      'aside.notes';
  var found = [];
  var pages = document.querySelectorAll(pageSelector);
  function report(page, element, edge, excess) {
    var text = (element.textContent || '').trim().replace(/\s+/g, ' ');
    found.push({page: page, kind: element.tagName.toLowerCase(),
      excerpt: text.slice(0, 60) || (element.getAttribute('src') || '')
        .slice(0, 60), edge: edge, excess: excess});
  }
  function crosses(box, rect, scale) {
    return Math.max(box.left - rect.left, rect.right - box.right,
      box.top - rect.top, rect.bottom - box.bottom) / scale > tolerance;
  }
  // Preserved spaces hang past the end of a wrapped line and draw nothing:
  // a text is judged by where its words are.
  function judgeWords(page, box, text, element, scale) {
    var word = /\S+/g;
    var range = document.createRange();
    for (var run = word.exec(text.textContent); run;
        run = word.exec(text.textContent)) {
      range.setStart(text, run.index);
      range.setEnd(text, run.index + run[0].length);
      var rects = range.getClientRects();
      for (var j = 0; j < rects.length; j++) {
        if (!fits(page, box, rects[j], element, scale)) { return; }
      }
    }
  }
  function fits(page, box, rect, element, scale) {
    var sides = {left: box.left - rect.left, right: rect.right - box.right,
      top: box.top - rect.top, bottom: rect.bottom - box.bottom};
    var edge = Object.keys(sides).reduce(function (a, b) {
      return sides[a] >= sides[b] ? a : b; });
    var excess = sides[edge] / scale;
    if (excess > tolerance) {
      report(page, element, edge, excess);
      return false;
    }
    return true;
  }
  // A box that paints nothing is not seen: what it holds is judged instead.
  // A paginating engine leaves such wrappers spanning its off-page columns.
  function paints(node, style) {
    return node.matches('img, hr, table, input, textarea, select, button, ' +
        'object, embed, ' + opaque) ||
        style.backgroundColor !== 'rgba(0, 0, 0, 0)' ||
        style.backgroundImage !== 'none' || style.boxShadow !== 'none' ||
        ['Top', 'Right', 'Bottom', 'Left'].some(function (side) {
          return parseFloat(style['border' + side + 'Width']) > 0;
        });
  }
  function visit(page, box, node, scale) {
    var style = window.getComputedStyle(node);
    if (style.display === 'none' || style.visibility === 'hidden' ||
        node.matches(hiddenParts)) { return; }
    var rect = node.getBoundingClientRect();
    if (rect.width > 0 && rect.height > 0 && paints(node, style) &&
        !fits(page, box, rect, node, scale)) { return; }
    // Only a box that clips or scrolls hides what outgrows it; anything else
    // shows it, where the rectangles of the content itself are measured.
    function hidesContent() {
      if (style.overflowX === 'visible') { return; }
      var excess = node.scrollWidth - node.clientWidth;
      if (node.clientWidth > 0 && !node.matches('svg') && excess > tolerance) {
        report(page, node, 'right', excess);
      }
    }
    if (node.matches(opaque)) {
      for (var k = 0; k < node.children.length; k++) {
        var drawn = node.children[k];
        var area = drawn.getBoundingClientRect();
        if (!drawn.matches(hiddenParts) && area.width > 0 && area.height > 0 &&
            !fits(page, box, area, drawn, scale)) { return; }
      }
      hidesContent();
      return;
    }
    var before = found.length;
    for (var i = 0; i < node.childNodes.length; i++) {
      var child = node.childNodes[i];
      if (child.nodeType === 1) {
        visit(page, box, child, scale);
      } else if (child.nodeType === 3 && child.textContent.trim()) {
        var range = document.createRange();
        range.selectNodeContents(child);
        if (Array.prototype.some.call(range.getClientRects(), function (line) {
              return crosses(box, line, scale);
            })) {
          judgeWords(page, box, child, node, scale);
        }
      }
    }
    // Name the innermost offender; a wrapper is named only when nothing
    // inside it explains what it hides.
    if (found.length === before) { hidesContent(); }
  }
  for (var p = 0; p < pages.length; p++) {
    var box = pages[p].getBoundingClientRect();
    var scale = pages[p].offsetWidth ? box.width / pages[p].offsetWidth : 1;
    var children = pages[p].children;
    for (var c = 0; c < children.length; c++) {
      visit(p + 1, box, children[c], scale || 1);
    }
  }
  return JSON.stringify({pages: pages.length, found: found});
})(__SELECTOR__, __TOLERANCE__)
"""


def dom_overflow_script(page_selector: str) -> str:
    """Return the JavaScript that reports what crosses each page box.

    Args:
        page_selector: CSS selector of the boxes content must stay in (a
            paged document's content area, a slide).

    Returns:
        An expression evaluating to a JSON string.
    """
    return _SCRIPT.replace("__SELECTOR__", json.dumps(page_selector)).replace(
        "__TOLERANCE__", str(_TOLERANCE_PX)
    )


def dom_fit_script(page_selector: str, min_font_pt: float) -> str:
    """Return the JavaScript that scales what is wider than its column.

    Equations and tables that no line breaking could fit are reduced, never
    below ``min_font_pt``: what would need less is left for the guard to
    refuse.

    Args:
        page_selector: CSS selector of the page boxes.
        min_font_pt: The smallest legible size the layout declares.

    Returns:
        An expression evaluating to the number of elements scaled.
    """
    return (
        _FIT_SCRIPT.replace("__SELECTOR__", json.dumps(page_selector))
        .replace("__TOLERANCE__", str(_TOLERANCE_PX))
        .replace("__FLOOR__", str(min_font_pt * _PX_PER_PT))
    )


def fit_dom_elements(
    evaluate: Callable[[str], object],
    page_selector: str,
    *,
    min_font_pt: float,
) -> int:
    """Scale the elements wider than their column in the loaded document.

    Returns:
        How many were scaled.

    Raises:
        RuntimeError: When the page did not answer.
    """
    answer = evaluate(dom_fit_script(page_selector, min_font_pt))
    if not isinstance(answer, (int, float)):
        raise RuntimeError("the fitting pass got no answer from the page")
    return int(answer)


def find_dom_overflows(
    evaluate: Callable[[str], object], page_selector: str
) -> list[Overflow]:
    """Return what crosses its page box in the loaded document.

    Args:
        evaluate: Runs JavaScript in the page and returns its value.
        page_selector: CSS selector of the page boxes.

    Raises:
        RuntimeError: When the page did not answer, or has no box that
            matches: a check of nothing is not a passed check.
    """
    answer = evaluate(dom_overflow_script(page_selector))
    if not isinstance(answer, str):
        raise RuntimeError("the overflow check got no answer from the page")
    data = json.loads(answer)
    if not data["pages"]:
        raise RuntimeError(f"no page box matches {page_selector!r}")
    return [
        Overflow(
            item["page"],
            item["kind"],
            item["excerpt"],
            item["edge"],
            item["excess"] * _MM_PER_PX,
        )
        for item in data["found"]
    ]


def require_dom_fits(
    evaluate: Callable[[str], object], page_selector: str, *, source: str
) -> None:
    """Raise when anything in the loaded document crosses its page box.

    Raises:
        LayoutOverflowError: Naming page, element, text and overshoot.
    """
    overflows = find_dom_overflows(evaluate, page_selector)
    if overflows:
        raise LayoutOverflowError(source, overflows)
