"""The command line and manual plumbing the editor apps share."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import pytest

from epy_export._core._runtimes import _editor_cli as cli
from epy_export._core._runtimes import _winreg_assoc as wa

ASSOCIATION = wa.Association(
    app_name="epy_demo",
    display_name="epy_demo",
    description="A demo editor.",
    extensions=(".md", ".qmd"),
    ext_description="Markdown",
    launch_module=None,
)


def test_register_prints_each_change_and_the_extensions(monkeypatch, capsys):
    seen: dict[str, object] = {}

    def fake_register(assoc, *, make_default):
        seen["args"] = (assoc, make_default)
        return ["one", "two"]

    monkeypatch.setattr(wa, "register", fake_register)
    assert cli.run_register(ASSOCIATION, make_default=False) == 0
    out = capsys.readouterr().out
    assert seen["args"] == (ASSOCIATION, False)
    assert "one\ntwo" in out
    assert ".md / .qmd file > Open with > epy_demo." in out
    assert "Settings" not in out


def test_register_make_default_opens_the_default_apps_settings(
    monkeypatch, capsys
):
    opened: list[object] = []
    monkeypatch.setattr(wa, "register", lambda *a, **k: [])
    monkeypatch.setattr(wa, "open_default_apps_settings", opened.append)
    assert cli.run_register(ASSOCIATION, make_default=True) == 0
    out = capsys.readouterr().out
    assert opened == [ASSOCIATION]
    assert "Pick each extension (.md, .qmd)" in out


def test_register_runtime_error_returns_2(monkeypatch, capsys):
    def refuse(*_a, **_k):
        raise RuntimeError("not windows")

    monkeypatch.setattr(wa, "register", refuse)
    assert cli.run_register(ASSOCIATION, make_default=False) == 2
    assert "error: not windows" in capsys.readouterr().err


def test_unregister_reports_nothing_to_remove(monkeypatch, capsys):
    monkeypatch.setattr(wa, "unregister", lambda assoc: [])
    assert cli.run_unregister(ASSOCIATION) == 0
    assert "Nothing to remove." in capsys.readouterr().out


def test_unregister_prints_each_removed_change(monkeypatch, capsys):
    monkeypatch.setattr(wa, "unregister", lambda assoc: ["gone"])
    assert cli.run_unregister(ASSOCIATION) == 0
    assert "gone" in capsys.readouterr().out


def test_unregister_runtime_error_returns_2(monkeypatch, capsys):
    def refuse(_assoc):
        raise RuntimeError("not windows")

    monkeypatch.setattr(wa, "unregister", refuse)
    assert cli.run_unregister(ASSOCIATION) == 2
    assert "error: not windows" in capsys.readouterr().err


class _Stream:
    def __init__(self, error: type[Exception] | None = None) -> None:
        self.calls: list[dict[str, str]] = []
        self.error = error

    def reconfigure(self, **kwargs: str) -> None:
        self.calls.append(kwargs)
        if self.error is not None:
            raise self.error("closed")


def test_ensure_utf8_streams_reconfigures_every_stream(monkeypatch):
    out, err = _Stream(), _Stream(error=OSError)
    monkeypatch.setattr(sys, "stdout", out)
    monkeypatch.setattr(sys, "stderr", err)
    cli.ensure_utf8_streams()
    assert out.calls == [{"encoding": "utf-8", "errors": "replace"}]
    assert len(err.calls) == 1


def test_ensure_utf8_streams_skips_none_and_plain_streams(monkeypatch):
    monkeypatch.setattr(sys, "stdout", None)
    monkeypatch.setattr(sys, "stderr", object())
    cli.ensure_utf8_streams()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("files", nargs="*")
    parser.add_argument("--register", action="store_true")
    parser.add_argument("--unregister", action="store_true")
    parser.add_argument("--set-default", action="store_true")
    parser.add_argument("--as-default", action="store_true")
    return parser


@pytest.mark.parametrize(
    ("argv", "expected"),
    [
        (["--unregister"], "unregister"),
        (["--register", "--as-default"], "register:True"),
        (["--register"], "register:False"),
        (["--set-default"], "set_default"),
        (["a.md"], "gui:['a.md']"),
    ],
)
def test_dispatch_runs_the_entry_point_the_flags_select(argv, expected):
    seen: list[str] = []

    def entry(label: str, code: int):
        def run(*args: object) -> int:
            seen.append(label + "".join(f":{a}" for a in args))
            return code

        return run

    result = cli.dispatch(
        argv,
        parser=_parser(),
        register=entry("register", 3),
        unregister=entry("unregister", 4),
        set_default=entry("set_default", 5),
        gui=entry("gui", 6),
    )
    assert seen == [expected]
    assert result > 0


@pytest.fixture
def manual_package(tmp_path: Path, monkeypatch) -> str:
    root = tmp_path / "epy_manualdemo"
    templates = root / "_config" / "_templates"
    media = root / "_config" / "_media"
    for folder in (root, root / "_config", templates, media):
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "__init__.py").write_text("", encoding="utf-8")
    body = "![logo](__LOGO__) ![shot](__SHOT__)"
    (templates / "welcome.md").write_text(body, encoding="utf-8")
    (templates / "welcome_es.md").write_text(body, encoding="utf-8")
    for name in ("logo.png", "shot.png", "shot_es.png"):
        (media / name).write_bytes(b"png")
    monkeypatch.syspath_prepend(str(tmp_path))
    return "epy_manualdemo"


IMAGES = {"__LOGO__": (False, "logo.png"), "__SHOT__": (True, "shot.png")}


def test_manual_points_every_placeholder_at_a_bundled_image(manual_package):
    text = cli.load_manual_text(manual_package, "welcome.md", IMAGES)
    assert "__" not in text
    assert "logo.png" in text
    assert "shot.png" in text


def test_spanish_manual_resolves_the_spanish_screenshot(manual_package):
    text = cli.load_manual_text(manual_package, "welcome_es.md", IMAGES)
    assert "logo.png" in text
    assert "shot_es.png" in text


def test_manual_refuses_a_missing_image_naming_it(manual_package):
    images = {**IMAGES, "__GONE__": (False, "gone.png")}
    with pytest.raises(FileNotFoundError, match="gone.png") as caught:
        cli.load_manual_text(manual_package, "welcome.md", images)
    assert "epy_manualdemo/_config/_media" in str(caught.value)


def test_manual_refuses_a_missing_document(manual_package):
    with pytest.raises(FileNotFoundError):
        cli.load_manual_text(manual_package, "nope.md", IMAGES)
