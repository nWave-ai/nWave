"""The keys a legacy workflow file accepts at each of its three levels, and the field names the command line reserves.

Copied from the legacy reader (toml_schema_reader.py) for the shadow; the reader keeps its copy until the
cutover, which removes this one's twin.
"""

from __future__ import annotations


TOP_KEYS = frozenset({"step"})
API_VERSION_KEY = "api"
# The judge tables of an api = 1 file. workflow_file reads them before the key check, so their names are not refused there.
API_JUDGE_TABLE_KEYS = frozenset({"check", "judge"})
API_TOP_KEYS = frozenset({"reads", "template", "document", "role", "cycle"}) | (
    API_JUDGE_TABLE_KEYS
)
API_ROLE_KEYS = frozenset({"id", "agents", "recipe", "records", "name_min_chars"})
API_CYCLE_KEYS = frozenset(
    {
        "id",
        "kind",
        "role",
        "step",
        "limit_key",
        "verdicts_per_identity",
        "closes_findings_on",
        "finding_min_chars",
    }
)
API_STEP_KEYS = frozenset(
    {"produces", "completion", "stale", "template", "display", "sizes_key"}
)
STEP_KEYS = frozenset(
    {
        "id",
        "title",
        "help",
        "needs",
        "repeat",
        "replay",
        "verdict",
        "prereview",
        "field",
        "skills",
        "sizes",
        "pauses",
    }
)
FIELD_KEYS = frozenset(
    {
        "name",
        "kind",
        "help",
        "required",
        "choices",
        "min_items",
        "max_items",
        "min_chars",
        "expect",
        "covers",
        "covers_sentences",
        "cross_with",
        "categories",
        "needs_ids",
        "prefix_ids",
        "ids",
        "evidence_chars",
        "decides",
        "contract",
        "locator_ids",
        "verifies",
        "after_craft",
        "runs_on",
        "generated",
        "predicted_by",
        "decided_by",
        "checked_claims",
        "review",
        "must_fail",
        "names_tests",
        "compare_baseline",
        "fallback",
        "verify",
        "rows",
        "report",
        "bound",
        "required_sizes",
    }
)
RESERVED_FIELD_NAMES = frozenset({"item", "root", "workspace"})
