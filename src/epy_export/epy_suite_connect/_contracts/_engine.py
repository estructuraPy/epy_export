"""What an engine is, and what a caller may ask one for.

Types, and the one question about the layouts. No engine is named here
and nothing is imported from a sibling: the catalog names them, the
adapters reach them and the identity door is reached by name at call
time, so a machine with none of the family installed still loads this
module and can still say what it would need.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass

from ..._core._backends import BackendUnavailableError
from ..._core._styles._door import list_layout_ids

__all__ = [
    "DOCUMENT_TYPES",
    "Engine",
    "EngineUnavailableError",
    "RenderOptions",
    "appearances",
]


def appearances() -> tuple[str, ...]:
    """Return the layout vocabulary shared across the family.

    The names are not kept here. ePy Docs owns the layouts and publishes
    their ids through its identity door, so this asks it every time and
    there is no second list to drift from the first.

    Returns:
        The layout ids, in the order the owner publishes them.

    Raises:
        BackendUnavailableError: Naming what is missing, when ePy Docs
            cannot be reached.
    """
    return tuple(list_layout_ids())


DOCUMENT_TYPES: tuple[str, ...] = (
    "report",
    "paper",
    "book",
    "notebook",
    "comic",
    "letter",
    "magazine",
    "memo",
    "quotation",
)
"""The kinds of document the generic writer can build.

Kept here, beside the layouts, for one reason: inside a frozen bundle
the engine that publishes them cannot be imported at all, so a dialog
that asked IT could not be built and the whole export entry stayed
unreachable. This tuple is what a window is drawn from; a test compares
it against the engine wherever the engine can be reached, so the two
cannot drift in silence.
"""


# One condition, one name. "The engine is not installed" and "the
# backend could not be loaded" are the same fact, and giving it two
# classes is exactly the duplication this library exists to end -- a
# caller cannot know which of the two to catch, so it catches one and
# the other escapes. Measured: a consumer's test asked for
# EngineUnavailableError and got BackendUnavailableError from a code
# path two frames deeper.
#
# The alias is kept because "engine" is the word this layer speaks in,
# and the dispatcher's message says which ENGINE is missing.
EngineUnavailableError = BackendUnavailableError


@dataclass(frozen=True)
class Engine:
    """One way of turning a source document into a finished one.

    Attributes:
        engine_id: Short id, as a catalog and an interface use it.
        label: What a person reads in a menu.
        module: The importable package that does the work.
        formats: Formats this engine can produce, in offer order.
        themed: Whether it accepts an appearance name.
        purpose: One line saying what kind of document it makes, shown
            beside the choice so the choice can be made knowingly.
    """

    engine_id: str
    label: str
    module: str
    formats: tuple[str, ...]
    themed: bool
    purpose: str


@dataclass(frozen=True)
class RenderOptions:
    """Everything an engine might need beyond the source and the format.

    Bundled rather than passed as a widening list of keywords, for one
    reason: an adapter can then say which fields it understands, and the
    dispatcher can REFUSE a field meant for a different engine instead of
    dropping it.

    That refusal is the point. Asking ePy Reports for a journal profile
    used to be silently ignored, so a caller who believed they had asked
    for a journal draft got a report and no signal. It is the same
    failure the format check already refuses by name -- "silently
    producing two of three requested files is how a caller comes to
    believe it has a .docx it never got" -- and it deserves the same
    answer.

    Attributes:
        appearance: Layout name, for the engines that take one. Empty
            means undeclared, and ePy Docs refuses it by name: its
            layout is a required declaration with no default.
        journal_id: Journal profile, for ePy Papers only.
        author: Cover metadata, for the engines whose entry point
            accepts it. Reports and Slides are opened from a file and
            read what the document itself carries, so a deck takes its
            author from front matter and a report takes none.
        language: Document language.
        project_type: Cover subtitle.
        document_type: Which kind of document the generic writer
            should build, one of :data:`DOCUMENT_TYPES`. Read by
            ePy Docs alone: the other three engines ARE a document
            kind, so asking one of them for another is a question
            with no answer and is refused by name.
        source_kind: Whether the source is plain Markdown or Quarto.
            Explicit, never guessed from the suffix: epy_reports feeds
            Quarto with directives in it and epy_craft feeds plain
            Markdown, and the two entry points into epy_docs are
            different methods. Guessing means one of them silently gets
            the wrong reader.
    """

    appearance: str = ""
    journal_id: str = ""
    author: Mapping[str, str] | None = None
    language: str = "es"
    project_type: str = ""
    source_kind: str = "markdown"
    document_type: str = "report"

    def named_fields(self) -> tuple[str, ...]:
        """Return the fields carrying something other than their default.

        Returns:
            Field names the caller actually set, so an adapter can name
            the ones it does not understand.
        """
        empty = RenderOptions()
        return tuple(
            name
            for name in (
                "appearance",
                "journal_id",
                "author",
                "language",
                "project_type",
                "source_kind",
                "document_type",
            )
            if getattr(self, name) != getattr(empty, name)
        )
