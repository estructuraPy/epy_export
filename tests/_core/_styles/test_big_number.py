"""The big-number device: which callouts get it, and what is marked."""

from __future__ import annotations

from epy_export._core._styles._big_number import (
    BIG_NUMBER_CLASS,
    big_number_kinds,
    mark_big_numbers,
)

IMPORTANT = (
    '<div class="callout callout-important">'
    '<div class="callout-title"><p>Base shear 7</p></div>'
    "<p>Total &amp; peak: 1,250 kN at <b>3.5</b> s</p></div>"
)
NOTE = '<div class="callout callout-note"><p>Value 42</p></div>'
SPAN = f'<span class="{BIG_NUMBER_CLASS}">'


def test_only_an_identity_that_declares_the_device_names_kinds() -> None:
    assert big_number_kinds("creative", "magazine") == ("important",)
    assert big_number_kinds("creative", "paper") == ()
    assert big_number_kinds("creative", "comic") == ()
    assert big_number_kinds("corporate", "magazine") == ()


def test_the_first_number_of_the_body_is_wrapped_not_the_title() -> None:
    marked = mark_big_numbers(IMPORTANT, "creative", "magazine")

    assert f"Total &amp; peak: {SPAN}1,250</span> kN at <b>3.5</b> s" in marked
    assert "<p>Base shear 7</p>" in marked
    assert marked.count(SPAN) == 1


def test_other_kinds_and_other_text_are_left_alone() -> None:
    page = (
        "<!DOCTYPE html><!-- a --><p>9 &#169; <br/>x</p>"
        f'{NOTE}<img src="a">'
    )

    assert mark_big_numbers(page, "creative", "magazine") == page
    assert mark_big_numbers(IMPORTANT, "corporate", "magazine") == IMPORTANT


def test_each_callout_is_marked_once() -> None:
    marked = mark_big_numbers(IMPORTANT * 2 + "<?x y>", "creative", "magazine")

    assert marked.count(SPAN) == 2
    assert marked.endswith("<?x y>")
