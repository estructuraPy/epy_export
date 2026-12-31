"""The boundary through which this library reaches its sibling engines.

Everything under here names epy_reports, epy_slides, epy_papers or
epy_docs. Nothing outside it does. That is the suite's own convention
(``epy_suite_connect`` is the sole cross-library boundary), and here it
carries its full weight: this library exists to BE that boundary for the
four applications, so the line has to be visible.

The three concerns are separated as the standard describes: what an
engine is (``_contracts``), which engines exist (``_data``), and how each
one is actually driven (``_adapters``). One adapter per producing
sibling is what let the dispatcher stop asking which engine it was
holding.

``_contracts`` also holds the application hand-off (``_handoff``): how
one ePy application resolves and launches another, and the versioned
request envelope it passes. It is stdlib-only, so a core library can use
it without Qt or a provider SDK; ``tests/test_import_isolation.py`` keeps
it that way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from epy_export import zepy
from epy_export._core import _provider_prefs as provider_prefs
from epy_export._core._backends import (
    ENV_DOCS_PYTHON,
    BackendUnavailableError,
    RenderFailedError,
    Route,
    backend_present,
    backend_route,
    load_backend,
)
from epy_export._core._files import _bib as bibtex
from epy_export._core._files import _deb as debian_package
from epy_export._core._files import _icon as icon_writer
from epy_export._core._files import write_text_atomic
from epy_export._core._files._package import (
    PackageError,
    package_project,
    read_project_package,
    restore_project_package,
)
from epy_export._core._files._templates import (
    delete_template,
    list_templates,
    load_template,
    save_template,
)
from epy_export._core._files._theme_files import (
    list_user_theme_files,
    write_user_theme_json,
)
from epy_export._core._files._versions import content as kepy_content
from epy_export._core._files._versions import diff as kepy_diff
from epy_export._core._files._versions import restore as kepy_restore
from epy_export._core._files._versions import version_diff as kepy_version_diff
from epy_export._core._files._versions import versions as kepy_versions
from epy_export._core._frontmatters import (
    is_truthy,
    parse_front_matter,
    parse_header_cells,
    parse_path_list,
    set_metadata_field,
    strip_front_matter,
)
from epy_export._core._identities import ORGANIZATION
from epy_export._core._markdown_writers import Repair as MathRepair
from epy_export._core._markdown_writers import normalize_math
from epy_export._core._markdown_writers._components import (
    collect_fenced_div,
    simplify_components_for_export,
)
from epy_export._core._markdown_writers._diagrams import (
    DiagramBlock,
    DiagramError,
    DiagramImageOwner,
    DiagramOwner,
)
from epy_export._core._markdown_writers._diagrams import (
    expand_blocks as expand_diagram_blocks,
)
from epy_export._core._markdown_writers._diagrams import (
    expand_blocks_as_images as expand_diagram_blocks_as_images,
)
from epy_export._core._markdown_writers._diagrams import fence as diagram_fence
from epy_export._core._markdown_writers._diagrams import (
    find_blocks as find_diagram_blocks,
)
from epy_export._core._markdown_writers._diagrams import (
    write_image as diagram_image,
)
from epy_export._core._markdown_writers._html import base_href
from epy_export._core._markdown_writers._labels import next_label_suffix
from epy_export._core._markdown_writers._plotly import (
    expand_plotly,
    figure_to_markdown,
    has_plotly,
    strip_plotly_for_export,
    uses_plotly,
)
from epy_export._core._markdown_writers._snippets import (
    Label,
    SnippetError,
    callout_kinds,
    callout_template,
    find_labels,
    image_markdown,
    kind_description,
    label_kinds,
    primary_placeholder,
)
from epy_export._core._markdown_writers._snippets import (
    template as snippet_template,
)
from epy_export._core._overflow_checks import (
    DECORATION_LAYER,
    FRAME_LAYER,
    LayoutOverflowError,
    Overflow,
    dom_fit_script,
    dom_overflow_script,
    find_dom_overflows,
    find_latex_overflows,
    find_pdf_overflows,
    fit_dom_elements,
    require_dom_fits,
    require_latex_fits,
    require_pdf_fits,
)
from epy_export._core._pdf_chunks import (
    Chunk,
    ChunkedDocument,
    join_chunks,
    seed_counters_js,
    split_document,
)
from epy_export._core._pdf_stamps import (
    add_footer,
    add_header,
    add_metadata,
    add_page_background,
    add_watermark,
    append_pdf,
    extract_anchor_pages,
    prepend_pdf,
    require_pdfs,
    scale_pages_to_width,
)
from epy_export._core._qt_printers import (
    application,
    await_js,
    print_to_pdf,
    release_view,
    remove_temp,
    wait_until,
)
from epy_export._core._runtimes import _winreg_assoc as file_association
from epy_export._core._runtimes import pin_system_icu
from epy_export._core._runtimes._editor_cli import (
    dispatch as dispatch_cli,
)
from epy_export._core._runtimes._editor_cli import (
    ensure_utf8_streams,
    load_manual_text,
    run_register,
    run_unregister,
)
from epy_export._core._runtimes._studio import (
    StudioEntry,
    registration_lines,
    unregistration_lines,
)
from epy_export._core._runtimes._studio import (
    launch_hint as studio_launch_hint,
)
from epy_export._core._runtimes._winreg_assoc import (
    Association as FileAssociation,
)
from epy_export._core._siblings._assistant import AssistantUnavailableError
from epy_export._core._siblings._assistant import (
    available as assistant_available,
)
from epy_export._core._siblings._assistant import (
    create_panel as create_assistant_panel,
)
from epy_export._core._styles._appearance import (
    AppearanceError,
    CustomTile,
    format_ids,
    identity_ids,
)
from epy_export._core._styles._appearance import label as appearance_label
from epy_export._core._styles._big_number import mark_big_numbers
from epy_export._core._styles._chrome import (
    CALLOUT_KINDS,
    ThemeDeclarationError,
    callout_colours,
    chrome_qss,
    themed_qss,
)
from epy_export._core._styles._chrome import blend as chrome_blend
from epy_export._core._styles._chrome import (
    contrast_text as chrome_contrast_text,
)
from epy_export._core._styles._chrome import darken as chrome_darken
from epy_export._core._styles._chrome import hex_to_rgb as chrome_hex_to_rgb
from epy_export._core._styles._chrome import is_dark as chrome_is_dark
from epy_export._core._styles._chrome import lighten as chrome_lighten
from epy_export._core._styles._chrome import (
    require_var as require_css_var,
)
from epy_export._core._styles._chrome import rgb_to_hex as chrome_rgb_to_hex
from epy_export._core._styles._chrome import (
    root_block as css_root_block,
)
from epy_export._core._styles._design import (
    BASE_BLOCKS as BASE_DESIGN_BLOCKS,
)
from epy_export._core._styles._design import (
    DESIGN_BLOCK_LABELS,
    DISCLOSURE_KINDS,
    DISCLOSURE_PRESETS,
    DesignBlockError,
    design_block,
    design_css,
    disclosure_block,
)
from epy_export._core._styles._design import (
    STATUS_BLOCKS as STATUS_DESIGN_BLOCKS,
)
from epy_export._core._styles._design import (
    block_labels as design_block_labels,
)
from epy_export._core._styles._design import (
    document_css as design_document_css,
)
from epy_export._core._styles._identity_css import (
    StyleError,
    identity_css,
    identity_css_parts,
)
from epy_export._core._styles._identity_read import (
    citation_options,
    citation_style,
    docs_asset,
    document_citations,
    document_path,
    read_identity,
)
from epy_export._core._styles._page_chrome import (
    page_chrome_css,
    page_chrome_data,
    page_sheet_mm,
    page_text_block,
)
from epy_export._core._styles._pick import pick as pick_theme
from epy_export._core._styles._theme_vars import (
    CSS_WEIGHTS,
    ThemeVars,
    font_stack,
    identity_colours,
    identity_theme_vars,
    user_theme_vars,
)
from epy_export._core._translations import DialogI18n, Translator
from epy_export._core._translations import is_change as i18n_is_change
from epy_export._core._translations import lookup as i18n_lookup
from epy_export._core._translations import (
    notify_observers as i18n_notify_observers,
)
from epy_export._core._translations import (
    translate_widget as i18n_translate_widget,
)
from epy_export._core._workspaces import (
    WorkspaceError,
    allocate_folder,
    root_for,
    set_root,
    write_markdown,
)
from epy_export._ui._theme import (
    DEFAULT_THEME,
    ThemeError,
    UserTheme,
    apply_chrome,
    chrome_theme_tiles,
    delete_user_theme,
    document_layout,
    is_user_theme,
    read_theme_file,
    read_user_theme,
    save_user_theme,
    theme_css,
    theme_display_name,
    theme_palette,
    theme_tile,
    use_namespace,
    user_theme_ids,
    user_theme_tiles,
)
from epy_export._ui._theme import apply as apply_theme
from epy_export._ui._theme import names as theme_names
from epy_export._ui._theme_style import contrast, dump_theme
from epy_export._ui._updates import open_releases
from epy_export._ui.design_insert import DesignInsertMixin
from epy_export._ui.theme_store import stored_palette
from epy_export._ui.user_theme_catalogue import (
    UserThemeCatalogue,
    merge_user_themes,
)
from epy_export.epy_suite_connect._adapters._adapter import (
    available as engine_available,
)
from epy_export.epy_suite_connect._adapters._adapter import (
    installed,
    render,
    understood_by,
)
from epy_export.epy_suite_connect._adapters._diagrams import (
    diagram_image_owner,
    diagram_owner,
)
from epy_export.epy_suite_connect._adapters._native_markdown import (
    BibtexError,
    CitationStyleError,
    MarkdownEngineError,
    citation_style_names,
    keep_docx_rows_whole,
    latex_support_preamble,
    markdown_to_docx,
    markdown_to_html,
    markdown_to_latex,
)
from epy_export.epy_suite_connect._adapters._native_slides import (
    markdown_to_pptx,
    markdown_to_slides_html,
)
from epy_export.epy_suite_connect._contracts._engine import (
    DOCUMENT_TYPES,
    Engine,
    RenderOptions,
    appearances,
)
from epy_export.epy_suite_connect._contracts._handoff import (
    CONTRACT_VERSION,
    Handoff,
    HandoffError,
    available,
    command,
    handoff,
    open_app,
)
from epy_export.epy_suite_connect._data._catalog import (
    ENGINES,
    engine,
    engine_ids,
)

SHIPPED_FIXES: tuple[dict[str, str], ...] = (
    {"module": "epy_export._core._identities", "literal": ORGANIZATION},
    {
        "module": "epy_export._core._pdf_stamps",
        "literal": "PDF pages to join were not found: ",
    },
    {"module": "epy_export._ui.app_header", "literal": "AppHeaderTitle"},
)
"""Build probes for a frozen application: each module ships with its literal.

epy_studio reads these rows from the door, so it names no private module of
epy_export; every row's module holds its literal (checked by the tests).
"""

if TYPE_CHECKING:
    from epy_export._ui._branding import load_branding_pixmap
    from epy_export._ui._chrome_palette import apply_qt_palette
    from epy_export._ui._screenshot import grab_widget, pump
    from epy_export._ui._theme_preview import ThemePreview
    from epy_export._ui._thumbnails import (
        custom_thumbnail,
        format_thumbnail,
        identity_thumbnail,
    )
    from epy_export._ui.app_header import (
        AppHeader,
        install_header,
        studio_launcher,
    )
    from epy_export._ui.appearance_gallery import AppearanceGallery
    from epy_export._ui.bib_dialog import BibEntryDialog
    from epy_export._ui.checklist_dialog import ChecklistDialog
    from epy_export._ui.design_block_dialog import DesignBlockDialog
    from epy_export._ui.diagram_insert import DiagramInsertDialog
    from epy_export._ui.docs_export_dialog import (
        DocsExportDialog,
        RenderWorker,
    )
    from epy_export._ui.editor_tab import (
        EditorTabMixin,
        ExternalOpenPage,
        PreviewView,
        error_page,
    )
    from epy_export._ui.editor_window import EditorWindowMixin, localize_asset
    from epy_export._ui.equation_dialog import EquationDialog
    from epy_export._ui.figure_dialog import FigureDialog
    from epy_export._ui.reconcile_dialog import ReconcileDialog, ReconcileError
    from epy_export._ui.schematic import (
        SCHEMATIC_ROLES,
        SchematicError,
        SchematicRegion,
        schematic_preview,
    )
    from epy_export._ui.table_dialog import TableDialog
    from epy_export._ui.theme_manager import (
        ThemeController,
        ThemeEditorDialog,
        ThemeGalleryDialog,
        initial_theme,
        theme_swatch,
        theme_thumbnail,
    )
    from epy_export._ui.theme_store import (
        DefaultsOwner,
        DoorThemeStore,
        ThemeStore,
    )
    from epy_export._ui.view_modes import (
        PREVIEW_VIEW,
        SOURCE_VIEW,
        SPLIT_VIEW,
        ViewModes,
    )
    from epy_export._ui.workflow_guide import WorkflowGuide
    from epy_export._ui.xref_dialog import CrossRefDialog, kind_plural

__all__ = [
    "LayoutOverflowError",
    "Overflow",
    "dom_fit_script",
    "dom_overflow_script",
    "find_dom_overflows",
    "fit_dom_elements",
    "require_latex_fits",
    "find_latex_overflows",
    "DECORATION_LAYER",
    "FRAME_LAYER",
    "find_pdf_overflows",
    "require_dom_fits",
    "require_pdf_fits",
    "Chunk",
    "ChunkedDocument",
    "join_chunks",
    "seed_counters_js",
    "split_document",
    "CONTRACT_VERSION",
    "DEFAULT_THEME",
    "SCHEMATIC_ROLES",
    "SHIPPED_FIXES",
    "Translator",
    "ENGINES",
    "ENV_DOCS_PYTHON",
    "Engine",
    "RenderFailedError",
    "Route",
    "backend_present",
    "backend_route",
    "engine",
    "engine_ids",
    "installed",
    "print_to_pdf",
    "remove_temp",
    "scale_pages_to_width",
    "understood_by",
    "wait_until",
    "citation_style",
    "document_citations",
    "document_path",
    "BackendUnavailableError",
    "DOCUMENT_TYPES",
    "DocsExportDialog",
    "ORGANIZATION",
    "RenderOptions",
    "RenderWorker",
    "add_footer",
    "add_header",
    "add_metadata",
    "add_page_background",
    "add_watermark",
    "append_pdf",
    "appearances",
    "apply_chrome",
    "engine_available",
    "await_js",
    "extract_anchor_pages",
    "load_backend",
    "pin_system_icu",
    "prepend_pdf",
    "render",
    "require_pdfs",
    "write_text_atomic",
    "AppHeader",
    "AppearanceError",
    "BibtexError",
    "CitationStyleError",
    "EditorTabMixin",
    "EditorWindowMixin",
    "ExternalOpenPage",
    "MarkdownEngineError",
    "PreviewView",
    "AppearanceGallery",
    "AssistantUnavailableError",
    "BibEntryDialog",
    "ChecklistDialog",
    "CrossRefDialog",
    "CustomTile",
    "DefaultsOwner",
    "DesignBlockDialog",
    "DiagramBlock",
    "DiagramError",
    "DiagramImageOwner",
    "DiagramInsertDialog",
    "DiagramOwner",
    "DialogI18n",
    "DoorThemeStore",
    "EquationDialog",
    "FigureDialog",
    "FileAssociation",
    "Handoff",
    "HandoffError",
    "Label",
    "MathRepair",
    "PackageError",
    "ReconcileDialog",
    "ReconcileError",
    "SchematicError",
    "SchematicRegion",
    "SnippetError",
    "StudioEntry",
    "StyleError",
    "TableDialog",
    "ThemeController",
    "ThemeEditorDialog",
    "ThemeError",
    "ThemeGalleryDialog",
    "ThemePreview",
    "ThemeStore",
    "UserTheme",
    "PREVIEW_VIEW",
    "SOURCE_VIEW",
    "SPLIT_VIEW",
    "ViewModes",
    "WorkflowGuide",
    "WorkspaceError",
    "allocate_folder",
    "appearance_label",
    "application",
    "apply_theme",
    "assistant_available",
    "available",
    "base_href",
    "bibtex",
    "callout_kinds",
    "callout_template",
    "chrome_theme_tiles",
    "citation_style_names",
    "collect_fenced_div",
    "command",
    "contrast",
    "create_assistant_panel",
    "custom_thumbnail",
    "debian_package",
    "delete_template",
    "delete_user_theme",
    "diagram_fence",
    "diagram_image",
    "diagram_image_owner",
    "diagram_owner",
    "dispatch_cli",
    "ensure_utf8_streams",
    "error_page",
    "keep_docx_rows_whole",
    "latex_support_preamble",
    "load_manual_text",
    "localize_asset",
    "markdown_to_docx",
    "markdown_to_html",
    "markdown_to_latex",
    "markdown_to_pptx",
    "markdown_to_slides_html",
    "run_register",
    "run_unregister",
    "document_layout",
    "dump_theme",
    "expand_diagram_blocks",
    "expand_diagram_blocks_as_images",
    "expand_plotly",
    "figure_to_markdown",
    "file_association",
    "find_diagram_blocks",
    "find_labels",
    "format_ids",
    "format_thumbnail",
    "get_suite_info",
    "grab_widget",
    "handoff",
    "has_plotly",
    "i18n_is_change",
    "i18n_lookup",
    "i18n_notify_observers",
    "i18n_translate_widget",
    "icon_writer",
    "identity_css",
    "identity_css_parts",
    "identity_ids",
    "identity_thumbnail",
    "image_markdown",
    "initial_theme",
    "install_header",
    "is_truthy",
    "is_user_theme",
    "kepy_content",
    "kepy_diff",
    "kepy_restore",
    "kepy_version_diff",
    "kepy_versions",
    "kind_description",
    "kind_plural",
    "label_kinds",
    "list_templates",
    "list_user_theme_files",
    "load_branding_pixmap",
    "load_template",
    "mark_big_numbers",
    "next_label_suffix",
    "normalize_math",
    "open_app",
    "open_releases",
    "package_project",
    "parse_front_matter",
    "parse_header_cells",
    "parse_path_list",
    "page_chrome_css",
    "page_chrome_data",
    "page_sheet_mm",
    "page_text_block",
    "pick_theme",
    "primary_placeholder",
    "provider_prefs",
    "pump",
    "read_project_package",
    "read_theme_file",
    "read_user_theme",
    "registration_lines",
    "release_view",
    "restore_project_package",
    "root_for",
    "save_template",
    "save_user_theme",
    "schematic_preview",
    "set_metadata_field",
    "set_root",
    "simplify_components_for_export",
    "snippet_template",
    "strip_front_matter",
    "strip_plotly_for_export",
    "studio_launch_hint",
    "studio_launcher",
    "theme_css",
    "theme_display_name",
    "theme_names",
    "theme_palette",
    "theme_swatch",
    "theme_thumbnail",
    "theme_tile",
    "unregistration_lines",
    "use_namespace",
    "user_theme_ids",
    "user_theme_tiles",
    "uses_plotly",
    "write_markdown",
    "write_user_theme_json",
    "zepy",
    "BASE_DESIGN_BLOCKS",
    "CALLOUT_KINDS",
    "CSS_WEIGHTS",
    "DESIGN_BLOCK_LABELS",
    "DISCLOSURE_KINDS",
    "DISCLOSURE_PRESETS",
    "DesignBlockError",
    "DesignInsertMixin",
    "STATUS_DESIGN_BLOCKS",
    "ThemeDeclarationError",
    "ThemeVars",
    "UserThemeCatalogue",
    "apply_qt_palette",
    "callout_colours",
    "chrome_blend",
    "chrome_contrast_text",
    "chrome_darken",
    "chrome_hex_to_rgb",
    "chrome_is_dark",
    "chrome_lighten",
    "chrome_qss",
    "chrome_rgb_to_hex",
    "css_root_block",
    "design_block",
    "design_block_labels",
    "design_css",
    "design_document_css",
    "disclosure_block",
    "font_stack",
    "citation_options",
    "docs_asset",
    "identity_colours",
    "identity_theme_vars",
    "read_identity",
    "require_css_var",
    "stored_palette",
    "themed_qss",
    "user_theme_vars",
    "merge_user_themes",
]

#: Qt widgets are published lazily (PEP 562): importing this door must not
#: load Qt, because every library pins the system ICU before Qt loads.
_QT_EXPORTS = {
    "DocsExportDialog": "docs_export_dialog",
    "RenderWorker": "docs_export_dialog",
    "apply_qt_palette": "_chrome_palette",
    "AppHeader": "app_header",
    "AppearanceGallery": "appearance_gallery",
    "DiagramInsertDialog": "diagram_insert",
    "custom_thumbnail": "_thumbnails",
    "format_thumbnail": "_thumbnails",
    "identity_thumbnail": "_thumbnails",
    "ReconcileDialog": "reconcile_dialog",
    "ReconcileError": "reconcile_dialog",
    "ThemeController": "theme_manager",
    "ThemeEditorDialog": "theme_manager",
    "ThemeGalleryDialog": "theme_manager",
    "ThemePreview": "_theme_preview",
    "DefaultsOwner": "theme_store",
    "DoorThemeStore": "theme_store",
    "ThemeStore": "theme_store",
    "WorkflowGuide": "workflow_guide",
    "EditorTabMixin": "editor_tab",
    "EditorWindowMixin": "editor_window",
    "ExternalOpenPage": "editor_tab",
    "PreviewView": "editor_tab",
    "error_page": "editor_tab",
    "localize_asset": "editor_window",
    "initial_theme": "theme_manager",
    "theme_swatch": "theme_manager",
    "theme_thumbnail": "theme_manager",
    "install_header": "app_header",
    "studio_launcher": "app_header",
    "SCHEMATIC_ROLES": "schematic",
    "SchematicError": "schematic",
    "SchematicRegion": "schematic",
    "schematic_preview": "schematic",
    "TableDialog": "table_dialog",
    "ChecklistDialog": "checklist_dialog",
    "FigureDialog": "figure_dialog",
    "CrossRefDialog": "xref_dialog",
    "kind_plural": "xref_dialog",
    "EquationDialog": "equation_dialog",
    "BibEntryDialog": "bib_dialog",
    "DesignBlockDialog": "design_block_dialog",
    "load_branding_pixmap": "_branding",
    "grab_widget": "_screenshot",
    "pump": "_screenshot",
    "PREVIEW_VIEW": "view_modes",
    "SOURCE_VIEW": "view_modes",
    "SPLIT_VIEW": "view_modes",
    "ViewModes": "view_modes",
}


def __getattr__(name: str) -> object:
    """Resolve the Qt-backed exports on first use."""
    if name in _QT_EXPORTS:
        import importlib  # noqa: PLC0415

        module = importlib.import_module(f"epy_export._ui.{_QT_EXPORTS[name]}")
        return getattr(module, name)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def get_suite_info() -> dict[str, str]:
    """Return package metadata for the cross-suite registry."""
    import epy_export as _pkg  # noqa: PLC0415

    return {
        "pkg": "epy_export",
        "version": getattr(_pkg, "__version__", "0.0.0"),
        "author": getattr(_pkg, "__author__", ""),
    }
