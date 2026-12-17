"""The boundary through which this library reaches its sibling engines.

Everything under here names epy_reports, epy_slides, epy_papers or
epy_docs. Nothing outside it does. That is the suite's own convention
(``epy_suite_connect`` is the sole cross-library boundary), and here it
carries its full weight: this library exists to BE that boundary for the
four applications, so the line has to be visible.

The three concerns are separated as the standard describes: what an
engine is (``_contract``), which engines exist (``_data``), and how each
one is actually driven (``_adapters``). One adapter per producing
sibling is what let the dispatcher stop asking which engine it was
holding.

``_contract`` also holds the application hand-off (``_handoff``): how
one ePy application resolves and launches another, and the versioned
request envelope it passes. It is stdlib-only, so a core library can use
it without Qt or a provider SDK; ``tests/test_import_isolation.py`` keeps
it that way.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from epy_export import zepy
from epy_export._core import _provider_prefs as provider_prefs
from epy_export._core._files import _bib as bibtex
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
from epy_export._core._frontmatter import (
    is_truthy,
    parse_front_matter,
    parse_header_cells,
    parse_path_list,
    set_metadata_field,
    strip_front_matter,
)
from epy_export._core._markdown import Repair as MathRepair
from epy_export._core._markdown import normalize_math
from epy_export._core._markdown._components import (
    collect_fenced_div,
    simplify_components_for_export,
)
from epy_export._core._markdown._diagrams import (
    DiagramBlock,
    DiagramError,
    DiagramImageOwner,
    DiagramOwner,
)
from epy_export._core._markdown._diagrams import (
    expand_blocks as expand_diagram_blocks,
)
from epy_export._core._markdown._diagrams import (
    expand_blocks_as_images as expand_diagram_blocks_as_images,
)
from epy_export._core._markdown._diagrams import fence as diagram_fence
from epy_export._core._markdown._diagrams import (
    find_blocks as find_diagram_blocks,
)
from epy_export._core._markdown._diagrams import write_image as diagram_image
from epy_export._core._markdown._html import base_href
from epy_export._core._markdown._labels import next_label_suffix
from epy_export._core._markdown._plotly import (
    expand_plotly,
    figure_to_markdown,
    has_plotly,
    strip_plotly_for_export,
    uses_plotly,
)
from epy_export._core._markdown._snippets import (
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
from epy_export._core._markdown._snippets import template as snippet_template
from epy_export._core._qt_print import application, release_view
from epy_export._core._runtime import _winreg_assoc as file_association
from epy_export._core._runtime._winreg_assoc import (
    Association as FileAssociation,
)
from epy_export._core._style._appearance import (
    AppearanceError,
    CustomTile,
    format_ids,
    identity_ids,
)
from epy_export._core._style._appearance import label as appearance_label
from epy_export._core._style._big_number import mark_big_numbers
from epy_export._core._style._identity_css import StyleError, identity_css
from epy_export._core._workspace import (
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
from epy_export.epy_suite_connect._adapters._diagrams import (
    diagram_image_owner,
    diagram_owner,
)
from epy_export.epy_suite_connect._contract._handoff import (
    CONTRACT_VERSION,
    Handoff,
    HandoffError,
    available,
    command,
    handoff,
    open_app,
)

if TYPE_CHECKING:
    from epy_export._ui._theme_preview import ThemePreview
    from epy_export._ui._thumbnails import (
        custom_thumbnail,
        format_thumbnail,
        identity_thumbnail,
    )
    from epy_export._ui.app_header import AppHeader, install_header
    from epy_export._ui.appearance_gallery import AppearanceGallery
    from epy_export._ui.diagram_insert import DiagramInsertDialog
    from epy_export._ui.reconcile_dialog import ReconcileDialog, ReconcileError
    from epy_export._ui.schematic import (
        SCHEMATIC_ROLES,
        SchematicError,
        SchematicRegion,
        schematic_preview,
    )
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
    from epy_export._ui.workflow_guide import WorkflowGuide

__all__ = [
    "CONTRACT_VERSION",
    "DEFAULT_THEME",
    "SCHEMATIC_ROLES",
    "AppHeader",
    "AppearanceError",
    "AppearanceGallery",
    "CustomTile",
    "DiagramBlock",
    "DiagramError",
    "DiagramImageOwner",
    "DiagramInsertDialog",
    "DefaultsOwner",
    "DiagramOwner",
    "DoorThemeStore",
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
    "StyleError",
    "ThemeController",
    "ThemeEditorDialog",
    "ThemeError",
    "ThemeGalleryDialog",
    "ThemePreview",
    "ThemeStore",
    "UserTheme",
    "WorkflowGuide",
    "WorkspaceError",
    "allocate_folder",
    "appearance_label",
    "apply_theme",
    "application",
    "available",
    "bibtex",
    "callout_kinds",
    "callout_template",
    "chrome_theme_tiles",
    "command",
    "contrast",
    "custom_thumbnail",
    "delete_template",
    "delete_user_theme",
    "diagram_fence",
    "diagram_image",
    "diagram_image_owner",
    "diagram_owner",
    "document_layout",
    "dump_theme",
    "expand_diagram_blocks",
    "expand_diagram_blocks_as_images",
    "file_association",
    "format_ids",
    "find_diagram_blocks",
    "find_labels",
    "format_thumbnail",
    "get_suite_info",
    "handoff",
    "identity_css",
    "mark_big_numbers",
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
    "label_kinds",
    "list_templates",
    "load_template",
    "open_app",
    "open_releases",
    "package_project",
    "parse_front_matter",
    "parse_header_cells",
    "parse_path_list",
    "primary_placeholder",
    "provider_prefs",
    "read_project_package",
    "read_theme_file",
    "read_user_theme",
    "release_view",
    "restore_project_package",
    "root_for",
    "save_template",
    "save_user_theme",
    "schematic_preview",
    "set_metadata_field",
    "set_root",
    "snippet_template",
    "strip_front_matter",
    "theme_css",
    "theme_names",
    "theme_display_name",
    "theme_palette",
    "theme_swatch",
    "theme_thumbnail",
    "theme_tile",
    "use_namespace",
    "user_theme_ids",
    "user_theme_tiles",
    "write_markdown",
    "zepy",
    "base_href",
    "collect_fenced_div",
    "expand_plotly",
    "figure_to_markdown",
    "has_plotly",
    "list_user_theme_files",
    "next_label_suffix",
    "normalize_math",
    "simplify_components_for_export",
    "strip_plotly_for_export",
    "uses_plotly",
    "write_user_theme_json",
]

#: Qt widgets are published lazily (PEP 562): importing this door must not
#: load Qt, because every library pins the system ICU before Qt loads.
_QT_EXPORTS = {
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
    "initial_theme": "theme_manager",
    "theme_swatch": "theme_manager",
    "theme_thumbnail": "theme_manager",
    "install_header": "app_header",
    "SCHEMATIC_ROLES": "schematic",
    "SchematicError": "schematic",
    "SchematicRegion": "schematic",
    "schematic_preview": "schematic",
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
