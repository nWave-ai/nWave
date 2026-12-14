"""The nwexpress location rows: the package resources nwexpress reads, the feature child it writes and the run record it keeps
(ADR-CORE-003 A2, A5 P15, P16, B1, B3 P12 and Amendment 3).

package is the nwexpress checkout that holds the schemas and templates, found from the module, never written. The feature
child is the nwexpress folder below the feature folder of a lane: it holds decision files only (REQUEST, summary, decisions,
trace). The run record (journal, review log, answers, size, examine level, mode, strategy, schema, baseline, kit record) is
the child nwexpress of the private lane folder git.private (Amendment 3, C1): it ends with the lane and is never kept out of
git by an ignore rule. Each file's name is the row's segment, so no literal path is written in the code.
"""

from nwcore.domain.location.location_kind import LocationKind
from nwcore.domain.location.location_row import LocationRow


NWEXPRESS_LOCATION_ROWS = (
    LocationRow(
        "home.plugins", LocationKind.CHILD, "plugins", parent="home.configuration"
    ),
    LocationRow("package", LocationKind.PACKAGE),
    LocationRow("package.templates", LocationKind.CHILD, "templates", parent="package"),
    LocationRow("package.schemas", LocationKind.CHILD, "schemas", parent="package"),
    LocationRow("package.admission", LocationKind.CHILD, "admission", parent="package"),
    LocationRow(
        "package.manifest",
        LocationKind.CHILD,
        "versions.toml",
        parent="package.templates",
    ),
    LocationRow(
        "package.request_template",
        LocationKind.CHILD,
        "request.md",
        parent="package.templates",
    ),
    LocationRow("feature.nwexpress", LocationKind.CHILD, "nwexpress", parent="feature"),
    LocationRow(
        "feature.nwexpress.summary",
        LocationKind.CHILD,
        "summary.md",
        parent="feature.nwexpress",
    ),
    LocationRow(
        "feature.nwexpress.decisions",
        LocationKind.CHILD,
        "decisions.md",
        parent="feature.nwexpress",
    ),
    LocationRow(
        "feature.nwexpress.trace",
        LocationKind.CHILD,
        "trace.md",
        parent="feature.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress",
        LocationKind.CHILD,
        "nwexpress",
        parent="git.private",
    ),
    LocationRow(
        "git.private.nwexpress.journal",
        LocationKind.CHILD,
        "journal.jsonl",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.review",
        LocationKind.CHILD,
        "review.jsonl",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.slices",
        LocationKind.CHILD,
        "slices.json",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.answers",
        LocationKind.CHILD,
        "answers.json",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.size",
        LocationKind.CHILD,
        "size.json",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.pack",
        LocationKind.CHILD,
        "pack",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.size_journal",
        LocationKind.CHILD,
        "size.jsonl",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.examine_level",
        LocationKind.CHILD,
        "examine-level.json",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.mode",
        LocationKind.CHILD,
        "mode",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.strategy",
        LocationKind.CHILD,
        "strategy",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.schema",
        LocationKind.CHILD,
        "schema.toml",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.baseline",
        LocationKind.CHILD,
        "baseline.json",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "git.private.nwexpress.kit_record",
        LocationKind.CHILD,
        "kit.json",
        parent="git.private.nwexpress",
    ),
    LocationRow(
        "feature.nwexpress.request",
        LocationKind.CHILD,
        "REQUEST.md",
        parent="feature.nwexpress",
    ),
)

# The rows that hold the run record (ADR-CORE-003 Amendment 3, C1): the private lane folder's nwexpress child. They end with
# the lane; nothing ignores them, because they are never in the worktree. REQUEST is a decision and is not among them.
NWEXPRESS_RUN_RECORD_ROWS = (
    "git.private.nwexpress.journal",
    "git.private.nwexpress.review",
    "git.private.nwexpress.answers",
    "git.private.nwexpress.size",
    "git.private.nwexpress.size_journal",
    "git.private.nwexpress.examine_level",
    "git.private.nwexpress.mode",
    "git.private.nwexpress.strategy",
    "git.private.nwexpress.schema",
    "git.private.nwexpress.baseline",
    "git.private.nwexpress.slices",
    "git.private.nwexpress.kit_record",
)


def row_name(row_id: str) -> str:
    """The file name of a row of the table: the one spelling of a state file, read by every module that names it."""
    return next(row.segment for row in NWEXPRESS_LOCATION_ROWS if row.name == row_id)
