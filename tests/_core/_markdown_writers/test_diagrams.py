"""Diagram fences: found by the owner's kinds, validated, expanded, built."""

from __future__ import annotations

import pytest

from epy_export._core._markdown_writers import _diagrams as dg


class Owner:
    """A stand-in owner: two kinds, a validator and an HTML producer."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, str, str]] = []

    def diagram_kinds(self) -> tuple[str, ...]:
        return ("flowchart", "timeline")

    def diagram_kind_name(self, kind: str, language: str) -> str:
        return f"{kind}/{language}"

    def diagram_sample(self, kind: str, language: str) -> str:
        return f"{kind} sample {language}"

    def diagram_kind_of(self, source: str) -> str:
        return "flowchart"

    def diagram_validate(self, kind: str, source: str) -> None:
        if "bad" in source:
            raise ValueError("token 'bad' is not allowed")

    def diagram_html(
        self,
        kind: str,
        source: str,
        identity_id: str,
        language: str,
        *,
        searchable: bool = False,
    ) -> str:
        self.calls.append((kind, source, identity_id, language))
        if searchable:
            return f"<svg data-kind='{kind}'><text>{source}</text></svg>"
        return f"<svg data-kind='{kind}'>{source}</svg>"


def test_a_searchable_expansion_asks_the_owner_for_text_as_text():
    out = dg.expand_blocks(
        "```flowchart\na --> b\n```",
        Owner(),
        "academic",
        "en",
        searchable=True,
    )

    assert "<text>a --&gt; b</text>" in out or "<text>a --> b</text>" in out
    assert "<text>" not in dg.expand_blocks(
        "```flowchart\na --> b\n```", Owner(), "academic", "en"
    )


DOC = """# T

```flowchart
a --> b
```

```python
print(1)
```

  ~~~{.timeline title=x}
2020: start
  ~~~
"""


def test_find_blocks_reads_only_the_owners_kinds_with_lines() -> None:
    blocks = dg.find_blocks(DOC, ("flowchart", "timeline"))

    assert [(b.kind, b.source, b.line) for b in blocks] == [
        ("flowchart", "a --> b", 3),
        ("timeline", "2020: start", 11),
    ]
    assert DOC[blocks[0].start : blocks[0].end].startswith("```flowchart")
    assert dg.find_blocks(DOC, ()) == []


def test_find_blocks_reads_an_empty_body() -> None:
    (block,) = dg.find_blocks("```flowchart\n```\n", ("flowchart",))

    assert block.source == ""


def test_expand_replaces_blocks_and_leaves_other_code() -> None:
    owner = Owner()

    text = dg.expand_blocks(DOC, owner, "academic", "es")

    assert "```{=html}\n<svg data-kind='flowchart'>a --> b</svg>\n```" in text
    assert "<svg data-kind='timeline'>2020: start</svg>" in text
    assert "```python\nprint(1)\n```" in text
    assert "```flowchart" not in text
    assert owner.calls[0] == ("flowchart", "a --> b", "academic", "es")
    assert (
        dg.expand_blocks("no blocks", owner, "academic", "en") == "no blocks"
    )


def test_expand_names_the_line_and_kind_of_a_rejected_block() -> None:
    with pytest.raises(dg.DiagramError, match="flowchart diagram at line 1"):
        dg.expand_blocks("```flowchart\nbad\n```", Owner(), "x", "en")


def test_fence_builds_a_block_after_validating() -> None:
    assert dg.fence(Owner(), "timeline", "2020: a\n\n") == (
        "```diagram timeline\n2020: a\n```\n"
    )
    with pytest.raises(ValueError, match="not allowed"):
        dg.fence(Owner(), "timeline", "bad")


def test_an_unknown_kind_is_refused_by_name() -> None:
    with pytest.raises(dg.DiagramError, match="'pie'"):
        dg.refuse_unknown_kind(Owner(), "pie")
    with pytest.raises(dg.DiagramError, match="'pie'"):
        dg.fence(Owner(), "pie", "x")
    dg.refuse_unknown_kind(Owner(), "flowchart")


class ImageOwner(Owner):
    """An owner that also writes the drawing, one tiny file per call."""

    def diagram_write(self, kind, source, identity_id, language, path):
        path.write_text(f"{kind}|{identity_id}|{language}", encoding="utf-8")
        return path


def test_write_image_draws_into_the_file_the_suffix_names(tmp_path) -> None:
    target = tmp_path / "one.svg"

    out = dg.write_image(
        ImageOwner(), "flowchart", "a --> b", "classic", "en", target
    )

    assert out == target
    assert target.read_text(encoding="utf-8") == "flowchart|classic|en"


def test_write_image_refuses_a_bad_suffix_kind_or_source(tmp_path) -> None:
    owner = ImageOwner()
    with pytest.raises(dg.DiagramError, match="'bmp'"):
        dg.write_image(owner, "flowchart", "a", "x", "en", tmp_path / "a.bmp")
    with pytest.raises(dg.DiagramError, match="'pie'"):
        dg.write_image(owner, "pie", "a", "x", "en", tmp_path / "a.png")
    with pytest.raises(ValueError, match="bad"):
        dg.write_image(
            owner, "flowchart", "bad", "x", "en", tmp_path / "a.png"
        )


def test_expand_as_images_links_one_file_per_block(tmp_path) -> None:
    out = dg.expand_blocks_as_images(
        DOC, ImageOwner(), "classic", "es", tmp_path, "pdf"
    )

    first = tmp_path / "diagram_1.pdf"
    assert f"![]({first.as_posix()})" in out
    assert "```flowchart" not in out
    assert first.read_text(encoding="utf-8") == "flowchart|classic|es"
    assert (tmp_path / "diagram_2.pdf").is_file()


def test_expand_as_images_names_the_line_of_a_rejected_block(tmp_path) -> None:
    source = "# T\n\n```flowchart\nbad\n```\n"
    with pytest.raises(dg.DiagramError, match="line 3"):
        dg.expand_blocks_as_images(source, ImageOwner(), "x", "en", tmp_path)


def test_expand_as_images_refuses_an_unknown_format(tmp_path) -> None:
    with pytest.raises(dg.DiagramError, match="'gif'"):
        dg.expand_blocks_as_images(
            DOC, ImageOwner(), "x", "en", tmp_path, "gif"
        )


def test_expand_as_images_leaves_plain_text_unchanged(tmp_path) -> None:
    text = "# T\n\n```python\nx\n```\n"
    assert (
        dg.expand_blocks_as_images(text, ImageOwner(), "x", "en", tmp_path)
        == text
    )


OWNER_FORM = "```diagram flowchart The load path <1>\na --> b\n```\n"


def test_the_owners_fence_form_is_read_with_its_caption() -> None:
    (block,) = dg.find_blocks(OWNER_FORM, ("flowchart",))
    assert (block.kind, block.source, block.caption) == (
        "flowchart",
        "a --> b",
        "The load path <1>",
    )
    (plain,) = dg.find_blocks("```flowchart\na\n```\n", ("flowchart",))
    assert plain.caption == ""


def test_a_captioned_diagram_becomes_a_figure_with_its_caption() -> None:
    out = dg.expand_blocks(OWNER_FORM, Owner(), "corporate", "es")
    assert "<figure><svg data-kind='flowchart'>a --> b</svg>" in out
    assert "<figcaption>The load path &lt;1&gt;</figcaption></figure>" in out


def test_a_captioned_diagram_keeps_its_caption_as_an_image() -> None:
    from pathlib import Path

    class Images(Owner):
        def diagram_write(self, kind, source, identity_id, language, path):
            return path

    out = dg.expand_blocks_as_images(
        OWNER_FORM, Images(), "corporate", "es", Path("figs")
    )
    assert out == "![The load path <1>](figs/diagram_1.png)\n"
