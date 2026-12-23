"""Package metadata for the cross-suite registry."""

from __future__ import annotations

import pytest

from epy_export._core._runtimes import pin_system_icu
from epy_export.epy_suite_connect import get_suite_info

pin_system_icu()


def test_suite_info_names_this_package_and_its_version() -> None:
    import epy_export

    info = get_suite_info()

    assert info["pkg"] == "epy_export"
    assert info["version"] == epy_export.__version__


def test_the_qt_widgets_and_theme_helpers_resolve_to_their_modules() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._ui import app_header, theme_manager, workflow_guide

    assert door.AppHeader is app_header.AppHeader
    assert door.install_header is app_header.install_header
    assert door.ThemeController is theme_manager.ThemeController
    assert door.initial_theme is theme_manager.initial_theme
    assert door.WorkflowGuide is workflow_guide.WorkflowGuide


def test_the_workspace_and_provider_preference_names_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core import _provider_prefs, _workspaces
    from epy_export._ui import _theme

    assert door.provider_prefs is _provider_prefs
    for name in (
        "WorkspaceError",
        "allocate_folder",
        "root_for",
        "set_root",
        "write_markdown",
    ):
        assert getattr(door, name) is getattr(_workspaces, name)
    assert door.use_namespace is _theme.use_namespace
    assert door.document_layout is _theme.document_layout


def test_the_print_lifecycle_helpers_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core import _qt_printers as _qt_print

    assert door.application is _qt_print.application
    assert door.release_view is _qt_print.release_view


def test_the_snippet_palette_names_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._markdown_writers import _snippets

    for name in (
        "Label",
        "SnippetError",
        "callout_kinds",
        "callout_template",
        "find_labels",
        "image_markdown",
        "kind_description",
        "label_kinds",
        "primary_placeholder",
    ):
        assert getattr(door, name) is getattr(_snippets, name)
    assert door.snippet_template is _snippets.template


def test_the_front_matter_helpers_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core import _frontmatters as _frontmatter

    for name in (
        "is_truthy",
        "parse_front_matter",
        "parse_header_cells",
        "parse_path_list",
        "set_metadata_field",
        "strip_front_matter",
    ):
        assert getattr(door, name) is getattr(_frontmatter, name)


def test_an_unknown_attribute_still_raises() -> None:
    from epy_export import epy_suite_connect as door

    with pytest.raises(AttributeError):
        _ = door.not_a_public_name


def test_the_appearance_names_resolve_to_their_modules() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._ui import _thumbnails, appearance_gallery

    assert door.AppearanceGallery is appearance_gallery.AppearanceGallery
    assert door.identity_thumbnail is _thumbnails.identity_thumbnail
    assert door.format_thumbnail is _thumbnails.format_thumbnail
    assert door.identity_ids()[0] == "academic"
    assert "comic" in door.format_ids()
    assert issubclass(door.AppearanceError, ValueError)


def test_the_stylesheet_compiler_is_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._styles import _big_number, _identity_css

    assert door.identity_css is _identity_css.identity_css
    assert door.identity_css_parts is _identity_css.identity_css_parts
    assert door.StyleError is _identity_css.StyleError
    assert door.mark_big_numbers is _big_number.mark_big_numbers
    assert issubclass(door.StyleError, ValueError)


def test_the_label_the_custom_tiles_and_the_editor_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._styles import _appearance
    from epy_export._ui import _theme, _thumbnails, theme_manager

    assert door.appearance_label is _appearance.label
    label = door.appearance_label
    assert label("identity", "corporate", "es") == "Corporativo"
    assert label("format", "book", "en") == "Book"
    assert door.CustomTile is _appearance.CustomTile
    assert door.user_theme_tiles is _theme.user_theme_tiles
    assert door.custom_thumbnail is _thumbnails.custom_thumbnail
    assert door.ThemeEditorDialog is theme_manager.ThemeEditorDialog
    assert door.ThemeGalleryDialog is theme_manager.ThemeGalleryDialog


def test_the_theme_helpers_templates_and_versions_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._files import _templates, _versions
    from epy_export._ui import _theme, theme_manager

    assert door.theme_display_name is _theme.theme_display_name
    assert door.is_user_theme is _theme.is_user_theme
    assert door.user_theme_ids is _theme.user_theme_ids
    assert door.theme_tile is _theme.theme_tile
    assert door.chrome_theme_tiles is _theme.chrome_theme_tiles
    assert door.theme_thumbnail is theme_manager.theme_thumbnail
    assert door.theme_swatch is theme_manager.theme_swatch
    assert door.list_templates is _templates.list_templates
    assert door.load_template is _templates.load_template
    assert door.save_template is _templates.save_template
    assert door.delete_template is _templates.delete_template
    assert door.kepy_versions is _versions.versions
    assert door.kepy_content is _versions.content
    assert door.kepy_diff is _versions.diff
    assert door.kepy_restore is _versions.restore
    assert door.kepy_version_diff is _versions.version_diff


def test_the_project_package_door_names_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._files import _package

    assert door.package_project is _package.package_project
    assert door.read_project_package is _package.read_project_package
    assert door.PackageError is _package.PackageError
    assert door.restore_project_package is _package.restore_project_package


def test_the_bibtex_and_file_association_names_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._files import _bib
    from epy_export._core._runtimes import _winreg_assoc

    assert door.bibtex is _bib
    assert door.file_association is _winreg_assoc
    assert door.FileAssociation is _winreg_assoc.Association


def test_the_schematic_names_resolve_to_their_module() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._ui import schematic

    for name in (
        "SCHEMATIC_ROLES",
        "SchematicError",
        "SchematicRegion",
        "schematic_preview",
    ):
        assert getattr(door, name) is getattr(schematic, name)


def test_the_diagram_names_resolve_to_their_modules() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._markdown_writers import _diagrams
    from epy_export._ui import diagram_insert
    from epy_export.epy_suite_connect._adapters import _diagrams as binding

    assert door.DiagramInsertDialog is diagram_insert.DiagramInsertDialog
    assert door.diagram_owner is binding.diagram_owner
    assert door.DiagramError is _diagrams.DiagramError
    assert door.DiagramBlock is _diagrams.DiagramBlock
    assert door.DiagramOwner is _diagrams.DiagramOwner
    assert door.expand_diagram_blocks is _diagrams.expand_blocks
    assert door.diagram_fence is _diagrams.fence
    assert door.find_diagram_blocks is _diagrams.find_blocks


def test_the_theme_api_is_on_the_door() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._ui import _theme

    for name in (
        "ThemeError",
        "UserTheme",
        "delete_user_theme",
        "read_theme_file",
        "read_user_theme",
        "save_user_theme",
        "theme_css",
        "theme_palette",
    ):
        assert getattr(door, name) is getattr(_theme, name)
        assert name in door.__all__


def test_the_theme_application_and_release_names_are_public() -> None:
    import epy_export
    from epy_export import epy_suite_connect as door
    from epy_export._ui import _theme, _updates

    assert door.DEFAULT_THEME == _theme.DEFAULT_THEME
    assert door.apply_theme is _theme.apply
    assert door.theme_names is _theme.names
    assert door.open_releases is _updates.open_releases
    assert door.zepy is epy_export.zepy


def test_the_document_component_helpers_are_public() -> None:
    from epy_export import epy_suite_connect as door
    from epy_export._core._files import _theme_files
    from epy_export._core._markdown_writers import (
        _components,
        _html,
        _labels,
        _plotly,
    )
    from epy_export.epy_suite_connect import MathRepair

    assert door.base_href is _html.base_href
    assert door.next_label_suffix is _labels.next_label_suffix
    assert door.collect_fenced_div is _components.collect_fenced_div
    assert (
        door.simplify_components_for_export
        is _components.simplify_components_for_export
    )
    assert door.expand_plotly is _plotly.expand_plotly
    assert door.has_plotly is _plotly.has_plotly
    assert door.uses_plotly is _plotly.uses_plotly
    assert door.figure_to_markdown is _plotly.figure_to_markdown
    assert door.strip_plotly_for_export is _plotly.strip_plotly_for_export
    assert door.write_user_theme_json is _theme_files.write_user_theme_json
    assert door.list_user_theme_files is _theme_files.list_user_theme_files
    assert door.normalize_math("\\(x\\)").text == "$x$"
    assert MathRepair(text="", math_delimiters=0).math_delimiters == 0
    for name in (
        "base_href", "collect_fenced_div", "expand_plotly", "has_plotly",
        "figure_to_markdown", "list_user_theme_files", "MathRepair",
        "next_label_suffix", "normalize_math", "uses_plotly",
        "simplify_components_for_export", "strip_plotly_for_export",
        "write_user_theme_json",
    ):
        assert name in door.__all__


def test_every_name_a_consumer_takes_from_the_facade_is_on_the_door() -> None:
    """A consumer reaches the family through the door only.

    epy_books, epy_papers and epy_reports took stamping, backends, identity,
    chrome and the export dialog from the facade; the door now offers each
    of them, as the same object. The facade's engine ``available`` is the
    door's ``engine_available``: the door's own ``available`` answers for an
    application, not an engine.
    """
    import epy_export
    from epy_export import epy_suite_connect as door

    shared = (
        "BackendUnavailableError", "DOCUMENT_TYPES", "EngineUnavailableError",
        "ORGANIZATION", "RenderOptions", "add_footer", "add_header",
        "add_metadata", "add_page_background", "add_watermark", "append_pdf",
        "appearances", "apply_chrome", "eval_js", "extract_anchor_pages",
        "load_backend", "pin_system_icu", "prepend_pdf", "render",
        "require_pdfs", "write_text_atomic",
        # requested by epy_slides, epy_draft (suite_render), epy_studio and
        # epy_project (door_requests 2026-12-22)
        "ENGINES", "ENV_DOCS_PYTHON", "Engine", "LEGACY_ORGANIZATIONS",
        "RenderFailedError", "Route", "backend_present", "backend_route",
        "engine", "engine_ids", "installed", "print_to_pdf", "remove_temp",
        "scale_pages_to_width", "understood_by", "wait_until",
    )
    for name in shared:
        assert getattr(door, name) is getattr(epy_export, name), name
        assert name in door.__all__
    assert door.engine_available is epy_export.available
    assert door.engine_available is not door.available
    assert door.DocsExportDialog is epy_export.DocsExportDialog
    assert door.RenderWorker is epy_export.RenderWorker
    assert {"engine_available", "DocsExportDialog", "RenderWorker"} <= set(
        door.__all__
    )


def test_every_shipped_fix_names_a_module_that_holds_its_literal() -> None:
    import importlib
    import inspect

    from epy_export import epy_suite_connect as door

    assert door.SHIPPED_FIXES
    for row in door.SHIPPED_FIXES:
        assert set(row) == {"module", "literal"}
        module = importlib.import_module(row["module"])
        assert row["literal"] in inspect.getsource(module)
    # The shared header is imported lazily by every app: a frozen build must
    # be told to ship it (studio dropped its own hidden import for this row).
    modules = {row["module"] for row in door.SHIPPED_FIXES}
    assert "epy_export._ui.app_header" in modules
