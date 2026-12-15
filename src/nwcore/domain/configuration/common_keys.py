"""The names of the common configuration keys, declared once here and read by every tool that reads them.

A tool names a common key by importing its constant. No tool declares the name again: the row of the key is in
common_rows, and the key table assembles it (ADR-CORE-003 D1.1). The default documents root is the one literal of the
document folders: the kind folders themselves are rows of the location table, never literals.
"""

LANES_ROOT = "lanes.root"
LANES_TRUNK = "lanes.trunk"
LANES_DISPOSABLE = "lanes.disposable"
# The most lanes that may be open at once; one more open at or above it needs the human's words. Default 4 (ruling D1).
LANES_OPEN_LIMIT = "lanes.open_limit"
LANES_OPEN_LIMIT_DEFAULT = 4
ADR_DIRECTORY = "adr.directory"
DOCUMENTS_ROOT = "documents.root"
DOCUMENTS_ROOT_DEFAULT = "docs"
# The published prose of nWave. A documents place inside one of these folders would overwrite it or publish a produced
# document as product prose, so the default is declared data: a configured list replaces it.
DOCUMENTS_PROTECTED = "documents.protected"
DOCUMENTS_PROTECTED_DEFAULT = (
    "docs/guides",
    "nWave/skills",
    "nWave/templates",
    "nWave/agents",
)
PROJECT_DIRECTORY = "nwdes.project.directory"
FEATURE_DIRECTORY = "nwdes.feature.directory"
EPIC_DIRECTORY = "nwdes.epic.directory"
REVIEW_MAX_ROUNDS = "review.max_rounds"
REVIEW_BASIS = "review.basis"
REVIEW_CLASS_DECISION = "review.class_decision"
EXAMINE_LEVEL = "examine.level"
EXAMINE_PUBLIC = "examine.public"
# The sizes of a delivery that get an examination, and the sizes whose review runs per slice (ADR-CORE-004 Amendment 7).
# A size is S, M or L; a list names each size at most once. The defaults are the owner's table of Amendment 7.
EXAMINE_SIZES = "examine.sizes"
EXAMINE_SIZES_DEFAULT = ("M", "L")
REVIEW_SLICE_SIZES = "review.slice_sizes"
REVIEW_SLICE_SIZES_DEFAULT = ("L",)
DOCUMENTS_READABLE_BRIEF = "documents.readable_brief"
DOCUMENTS_HTML = "documents.html"
MODEL_RUNTIME = "model_runtime"
JEV = "jev"
CACHE_DIRECTORY = "cache.directory"
