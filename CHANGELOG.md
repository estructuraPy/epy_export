# Changelog

All notable changes to epy_export are documented in this file.
The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Changed

- **Breaking:** `ORGANIZATION`, the organisation every application stores its settings under, is `ePy Suite`. Settings saved under a previous name are not read.
- The `corporate` application palette is a neutral slate.

### Fixed

- The style registry names the page-art keys of epy_docs (`decorations.art_bleed_mm`, `art_reach_mm`, `art_fixed_sides`), so the `creative` and `handwritten` identities are no longer refused; a test fails when a published layout declares an unregistered key.
- - The PDF guard decides a line of text by the ink of its glyphs on all four sides and in any writing direction: a rotated or tall-fonted title inside its area is no longer refused for the font's declared box.

## [0.7.0] — 2026-12-31

### Added

- The PDF guard takes `decoration_bleed_mm`: vector page art tagged with the `DECORATION_LAYER` optional content layer may reach that far past the sheet. Text, pictures and untagged vector content stay held to the content area (epy_docs issue #10).
- `frame_reach_mm`: art tagged with `FRAME_LAYER` (panel frames, hand drawn rules) may reach that far past the content area, never off the sheet.

### Changed

- A vector path is measured where its clipping path lets it show.
- A line of text that reaches the edge of its area is measured by the ink of its glyphs: a large initial without a descender is no longer refused for one.

### Fixed

- An identity whose licensed font is missing is shown disabled, naming the font, instead of stopping the whole appearance gallery (issue #1).
- Tests that need Arial Narrow are skipped by name where it is absent, and the registry and base-href tests run outside Windows (issue #2).
- `diagram_fence` writes the suite's one fence form, `diagram <kind>`.
- The `.zepy` manifest keeps each leaf object on one line.
- A custom theme left out of a catalogue is reported by name.

### Removed

- A package whose only manifest is `manifiesto.epyson` is no longer read.

### Added

- `split_document`, `join_chunks` and `seed_counters_js`: a long paginated
  document is cut before its level-1 sections, printed in parts and joined
  with its links and bookmarks.

### Changed

- BREAKING: a project `.zepy` (schema 2) carries the `.kepy` store itself,
  so every table survives a restore, not only the section histories. A
  package narrowed to sections carries only those sections and their assets.
- BREAKING: `eval_js(..., timeout_ms=)` is replaced by `await_js`, which waits
  for the page's completion signal with no deadline, so the fit and overflow
  passes work on a document of any length. Only the death of the page's render
  process ends the wait without an answer.

### Fixed

- Closing an editor tab no longer hangs when its preview file is still held
  and `QTimer.singleShot` calls at once: the wait between removal attempts
  runs on a timer of its own.
- The overflow check no longer refuses a code line for the preserved spaces that
  hang past a wrapped line; a text is judged by where its words are.
- A namespaced document is restored to an older version through its owner's
  door instead of being refused.
- A preview directory is no longer left behind when the web engine releases
  its file a moment after reporting the blank page: the removal is retried
  within a declared grace, on close and when the view is destroyed.

## [0.6.0] — 2026-12-26

### Added

- View modes for editors with a preview: source only (F6), split (F7) and
  preview only, read mode (F8). `ViewModes` keeps the mode per application;
  `EditorWindowMixin._build_view_modes` applies it to every tab, and the
  assistant no longer writes into a read-only buffer.

## [0.5.2] — 2026-12-26

### Changed

- The wait for the web view while a preview directory is removed is bounded
  at 90 s: a loaded machine needed 30.5 s for one report.

### Added

- A Word table row never splits across pages: `markdown_to_docx` writes it
  so, and `keep_docx_rows_whole` does it for a document another program wrote.
- No-overflow guard: `require_pdf_fits` / `find_pdf_overflows` name every text
  span, image, drawing and annotation that crosses the page content area;
  `require_dom_fits` / `find_dom_overflows` ask the same of a rendered DOM.
- `fit_dom_elements` scales an equation or table wider than its column, never
  below the layout's smallest legible size.
- `page_text_block(identity, format)` gives the text width, body size and
  smallest legible size.
- A LaTeX body breaks long code lines and URLs and stretches a tight line
  (`fvextra`, `xurl`, `emergencystretch`).
- `require_latex_fits` / `find_latex_overflows` name the overfull boxes of a
  LaTeX log.
- The design CSS keeps table rows whole, repeats the header row, breaks long
  words and code; pictures are never taller than the text block.
- `add_header` / `add_footer` require `min_font_pt`; `page_chrome_data` returns
  it from the layout (`header_footer.min_size_pt`).
- `add_header` and `add_footer` scale a long text to its width and refuse one
  that would print below the layout's smallest legible size.

### Added

- **Per-page folio compositions and a tilted, shifted pull quote** are read from
  `decorations.flow` (`folio_compositions`, `pull_quote.rotate_deg`,
  `pull_quote.shift_mm`); an identity that declares a pull quote sets it
  between two rules.
- **Flow devices an identity declares are drawn.** `decorations.flow.pull_quote.gap_mm`
  sets the vertical gap of a pull quote and `decorations.flow.big_number`
  sets a big-number callout (`mark_big_numbers`, class `epy-big-number`);
  an identity that declares neither keeps its stylesheet byte for byte
  (guarded by stored digests of `corporate` and `handwritten`).
- **Decorations are drawn** (`draw_decoration`, `section_break_canvas`,
  `fitted_canvas`). The shapes `epy_docs` resolves for a layout's cover,
  chapter opener, page furniture, section break and fitted callout marks
  are drawn as inline SVG plus absolutely positioned text blocks that take
  the layout's own font variables, with the same hand-drawn wobble as the
  other engine. A token with no field, or a character no font has, is
  refused by name.
- The style registry names the reader of each consumed key (the
  stylesheet translator or the decoration drawer) and gives every deferred
  key a reason and a stage.
- `tests/test_init.py` guards that no source file imports, or names by
  string, a private path of a sibling library.

### Changed

- **A page format that numbers no heading is obeyed.** `identity_css(id, format)`
  takes `headings.numbering` from the composed style, so a magazine, memo,
  letter, comic or quotation draws no heading counters.
- **The layout list has one owner.** `APPEARANCES` is gone; ask
  `epy_export.appearances()`, which reads the ids from `epy_docs`'s identity
  door every time. The theme editor and the export dialog draw from it, and
  the dialog, when `epy_docs` cannot be reached, still opens, says what is
  missing and disables OK.
- `document_layout(name)` no longer maps an unknown name to `corporate`:
  an unknown name, or a custom theme whose layout `epy_docs` does not
  publish, raises `ValueError` naming it. A chrome-only palette (`craft`,
  `craft_dark`) carries no layout and answers `""`.
- Heading levels take their own `type_scale.hN.leading`; block code takes
  `code.block` (type scale and slant); `decorations.chapter_opener.title_color`
  colours the title inside `.epy-chapter-opener`.
- **Standard library layout.** `src/epy_export` is `_config` + `_core` +
  `_ui` + `epy_suite_connect` + `zepy.py`. `_core/_siblings.py` became the
  package `_core/_siblings/` (same import path). No public name moved.
- **The tests mirror the source one file per module.** Satellite files were
  merged into their mirror (`test_docs_gates` and `test_docs_out_of_process`
  into `_adapters/test_docs.py`, `test_pdf_join` into `_pdf_stamp/test_init.py`,
  and so on) with no assertion lost; `housekeeper.py` audits the mirror
  (`audit_faithful_mirror`).
- Coverage now counts branches and stays at 100 %.

### Fixed

- The style suite is green against `epy_docs` 6491e27 again: the registry
  knew none of `decorations.*` and `headings.keep_mm`, the heading leading
  was fixed to the body's, and the tests named a companion font, a
  paragraph mode and a heading leading the identity owner has since changed.
- The four-element result of `_theme._read_theme`, the dock types of
  `install_header` and the message-box parent of `ThemeController` no longer
  fail the type check.

### Removed

- **The `quotation` layout id is gone** (owner decision 2026-12-14: the retro
  look is `classic`). It leaves the layout list (nine names remain), the
  theme palette table and the tests. Asking for it is refused like any
  unknown appearance.

## [0.5.1] — 2026-11-23

### Fixed

- **The shared chrome is applied once per theme, not once per window.**
  Every `PaperWindow` or `MarkdownWindow` construction re-applied the full
  Qt stylesheet to the same `QApplication`; on Windows that call can take
  minutes with the family sheet, and the epy_papers suite hung in the
  window fixture. `apply_chrome` now records the applied theme on the
  application and skips an identical re-application; `apply` invalidates
  the record when the document theme changes.

## [0.5.0] — 2026-11-23

### Added

- **`.zepy`, the suite-wide report package.** `pack` writes a manifest
  before its members and records every member's size and SHA-256;
  `verify` recomputes them instead of trusting the archive; `unpack`,
  `open_folder`, `first_markdown` and `read_manifest` let any library
  read a package without knowing which application wrote it.
- **The shared application chrome.** App header, workflow guide, theme
  catalogue and manager, docs export dialog, sibling handoff and Studio
  connection live once here instead of once per editor.
- **Suite provider preferences and workspace roots.** The provider a
  person chooses and the folder an interface writes to survive a
  restart and are shared by the applications.
- **`open_releases`.** Every editor's update action points at the same
  release URL shape through one helper.

### Changed

- **PDF exports refuse output the fonts and references cannot support.**
  Unsafe glyphs, empty headings, manual heading numbers, unresolved
  cross-references and replacement glyphs stop the render with a named
  error instead of producing a document that looks finished.
- The ePy Docs adapter runs those gates for every export it drives.

### Fixed

- **The 100% coverage gate is green again.** The package reader, the
  shared chrome and the new PDF gates carry their own tests; no module
  is omitted and no test is skipped.

## [0.4.0] — 2026-09-08

### Added

- **`prepend_pdf` and `append_pdf`: joining a reader's own PDF pages to
  a rendered document.** WHERE a page is joined is the whole design.
  Pages joined BEFORE the stamping are numbered with the document;
  pages joined AFTER it are not. That is how a cover template supplied
  by the reader stays unnumbered front matter while annexes continue
  the body's numbering, without one change to how numbering works.

  A page of another size is FITTED to the document's sheet rather than
  left at its own: a cover drawn on A4 dropped into a Letter report is
  visibly the wrong size, and nobody who supplied a template asked for
  one page of their report to be a different shape. It is fitted, not
  stretched, and a page already the right size is left untouched --
  scaling by exactly one still rewrites the content stream.

  A file that is not there is named, and ALL of them are named at once:
  the library raises on the first it cannot open, so a reader who
  mistyped two paths would fix one, run again, and be told about the
  other. And the merge clones rather than building a fresh writer,
  because a fresh one drops the document catalogue and with it the
  named destinations the index links to.

- **`require_pdfs`: the same refusal, callable before rendering.** The
  check the joining does was only reachable BY joining, so an
  application that renders for a minute and then joins could only
  discover a mistyped path after paying for the render — and, in a
  window, deliver it as a bare "export failed" with no reason in it.
  It is one implementation and one message, used by the joining and by
  the callers that want to fail early.

## [0.3.0] — 2026-09-08

### Added

- **`backend_route`: one answer to "can this process reach the engine",
  and one that is right inside a frozen bundle.** Every application
  asked whether ePy Docs imports HERE, and PyInstaller closes
  `sys.path` to the bundle, so that question has a permanently wrong
  answer in every shipped executable: "export through ePy Docs" has
  been greyed out for every user since the first release, ePy Draft's
  DEFAULT engine included. The route answers `in_process` when the
  import works, `subprocess` when ePy Studio has named an interpreter
  that carries it, and `none` otherwise. `available()` and therefore
  `installed()` now ask the route rather than the import.

- **`ENV_DOCS_PYTHON`, with one home.** ePy Studio publishes the
  variable and the applications read it, and neither package depends on
  the other. Named here, where both already depend, a rename cannot
  leave one side listening for a variable the other stopped setting.

- **The ePy Docs render runs out of process when it has to.** The call
  sequence is built once as DATA and applied twice: to a writer imported
  here, or to one in the interpreter Studio found, reached with `-c` and
  handed the job on stdin. One definition, two executions, so a document
  cannot change because the renderer moved to another process — there is
  a corpus rendered the old way, and a test compares the two sequences
  against a real child interpreter.

  Three things the wrapper respects, all measured: the child's exit code
  is NOT the signal, because without Quarto the library swallows the
  failure, logs it at INFO and exits zero, so the produced files on disk
  are what is checked; the child's stderr travels back, because the
  library's own diagnosis is the message a reader can act on; and a
  child that hangs is given up on, because a wrong interpreter must not
  hang the application for ever.

- **`DOCUMENT_TYPES`, beside `APPEARANCES`.** A dialog that asked the
  engine for its layouts and document types could not be BUILT inside
  a frozen bundle, where the engine cannot be imported, so the export
  entry stayed unreachable for a second reason. Both vocabularies now
  live here, which every application already carries, and a test
  compares them with the engine wherever it can be reached so the
  copy cannot drift in silence.

- **`RenderOptions.document_type`, and the dispatcher forwards it.**
  The kind is chosen in a dialog and only ePy Docs reads it, but it
  stopped at the dispatcher, which always passed the default: a
  reader who asked for a notebook received a report and no signal,
  which is precisely the failure RenderOptions exists to refuse.
  Asking another engine for a document kind is now refused by name,
  and so is a kind nobody publishes -- symmetric with the appearance
  check, because a typo reaching the writer produces a document of
  the DEFAULT kind, which looks like a correct render of the wrong
  thing.

- **One export dialog for the three editors**, in `_ui`. It is the
  same two combos, the same directory picker, the same format
  checkboxes and the same three remembered keys in each of them;
  only the registry scope and the two translators differ, so those
  are passed in. Three copies of one window is the shape this suite
  has been paying for elsewhere. The subpackage is never imported by
  the facade, so a caller who only wants to read front matter still
  pays nothing for Qt.

## [0.2.0] — 2026-09-05

### Added
- **`is_truthy`**, the front-matter truth test the two editors each kept
  their own copy of. They differed only in how much of the rule their
  docstring wrote down; the accepted spellings were already identical,
  which is the shape a duplicate takes just before the two drift.

### Fixed
- **`extract_anchor_pages` raised on a PDF it promised to survive.** It
  added one to whatever pypdf answered for a destination's page number,
  and pypdf answers None for a destination it cannot place -- so a single
  unplaceable anchor raised TypeError inside the helper whose contract is
  "returns an empty dict rather than failing". Unplaceable anchors are
  skipped now.

### Changed
- A pinned pyright configuration, so this repository and a developer's
  local run evaluate the same tree. Zero errors, zero warnings.

## [0.1.0] — 2026-09-04

### Added

- **First cut of the shared export engine.** The ePy document family had
  five applications doing the same four things in separate copies. This
  library is where those now live once.

  - `_core/_pdf_stamp` — the PDF stamping that existed twice, as 546
    lines differing in eight, all of them comment text. Renamed from
    `_pdf_footer`: it stamps backgrounds, watermarks, headers, footers
    and metadata, and the footer is one of five. `creator` and
    `producer` became **required keywords with no default**, because
    four applications share one frozen runtime and a default there is a
    global that mislabels a PDF the day the wrong caller omits it.
  - `_core/_frontmatter` — the front-matter parser that existed twice,
    byte for byte. Ported unchanged, deliberately: every title, footer
    and watermark path already written was parsed by these exact rules,
    quoting quirks included.
  - `_core/_runtime` — the ICU pin that existed three times, two of its
    copies documenting that they mirrored the first.
  - `_core/_backends` — one answer to "is this engine here". The two
    bridges asked differently (`import_module` vs `find_spec`) and
    disagreed on a package that is present but broken. Both mechanisms
    are kept for their two different jobs: `backend_present` imports
    nothing, because it answers while a menu is being built;
    `load_backend` raises named, at the moment of use.
  - `_core/_qt_print` — the print plumbing, **with a clock per wait**.
    One shared clock makes every later budget the leftover of the
    earlier stage, which produces a deck of one blank page reported as a
    success. `wait_until` starts its own clock; that is why it exists.
  - `epy_suite_connect/` — the engine registry and one adapter per
    producing sibling, which is what dissolved the
    `if engine_id == "papers"` chain the dispatcher used to carry.

### Fixed

- **The two failures were one type.** The check that refuses a truncated
  PDF — written after a three-of-ten-page file passed a file-exists test
  — raised the *engine unavailable* error, so a partial document was
  reported to the reader as "epy_docs is not installed". One of those is
  fixed by installing something and the other never is. Split into
  `BackendUnavailableError` and `RenderFailedError`.
- **The LaTeX log is now read for every caller.** `epy_reports` had no
  equivalent check, so it has been accepting exactly this class of
  partial document.
- **An option meant for another engine is refused by name.** Passing a
  journal profile to ePy Reports was silently dropped, so a caller who
  believed they had asked for a journal draft received a report and no
  signal — the same failure the format check already refused.
- **A misspelled appearance is refused.** It otherwise reached the
  engine, which fell back to its own default, and the document arrived
  looking almost right.
- **`epy_papers` refuses to invent a journal.** Measured: an empty id
  reached `profile("")` and came back as a bare `KeyError: ''`.
