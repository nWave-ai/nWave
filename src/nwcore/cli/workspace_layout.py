"""The names and the reasons of a workspace's entries: which file or folder each entry is, which entries each verb reads
before it decides or writes, and the WHY of each read. Constants only; no effect is performed here."""

from __future__ import annotations


SCHEMA = "schema.toml"
TEMPLATES = "templates"
HANDOFF = "handoff.json"
JOURNAL = "journal.jsonl"
JOURNAL_LOCK = "journal.lock"
HANDOFF_LOCK = "handoff.lock"
RECORD_WRITES = (HANDOFF, f"{HANDOFF}.tmp", JOURNAL, JOURNAL_LOCK, HANDOFF_LOCK)
# The workspace entries the entry point reads, each with the kind it reads them as: a file or a folder.
ENTRIES: dict[str, tuple[str, str]] = {
    "schema": (SCHEMA, "file"),
    "templates": (TEMPLATES, "folder"),
    "handoff": (HANDOFF, "file"),
    "journal": (JOURNAL, "file"),
    "journal.lock": (JOURNAL_LOCK, "file"),
    "handoff.lock": (HANDOFF_LOCK, "file"),
}
# The entries each verb reads before it decides or writes (the shape check checks exactly these).
READS: dict[str, tuple[str, ...]] = {
    "next": ("schema", "templates", "journal", "journal.lock"),
    "status": ("schema", "templates", "journal", "journal.lock"),
    "stale": ("schema", "templates", "journal", "journal.lock"),
    "brief": ("schema", "templates", "handoff"),
    "prompt": ("schema", "templates", "journal", "journal.lock", "handoff"),
    "help": ("schema", "templates"),
    "record": (
        "schema",
        "templates",
        "journal",
        "journal.lock",
        "handoff",
        "handoff.lock",
    ),
    "replay": (
        "schema",
        "templates",
        "journal",
        "journal.lock",
        "handoff",
        "handoff.lock",
    ),
}
RECORD_KEYS = frozenset({"seq", "step", "revision", "recorded_at", "values", "given"})
RECORD_REQUIRED = frozenset({"seq", "step", "revision", "recorded_at", "values"})
GIVEN_KEYS = frozenset({"scalars", "items"})
KIND_WHY = "a workspace entry is read as one kind, a file or a folder, and an entry of the other kind cannot be read as the workspace it names"
WORKFLOW_WHY = "every verb reads the workflow the workspace holds, and a workflow that cannot be read gives no steps and no parameters"
TEMPLATE_WHY = "a step's parameters are the tags of its template, and a template that cannot be read as text declares none"
HANDOFF_WHY = "the handoff holds the facts of the workspace, and a verb that records, briefs or prompts from them cannot run without them"
JOURNAL_WHY = "the journal is the history that decides the next step and the counts, and a line that is not a record cannot be read"
UNTERMINATED_WHY = "a record appended to a journal whose last line has no line feed is glued onto that line, which corrupts the journal for every verb"
REQUEST_WHY = "a prompt binds the request text the file holds, and a file that is not UTF-8 text binds none"
