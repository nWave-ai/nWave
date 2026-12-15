"""The root vocabulary: the three root flags and the four root refusals that every nWave tool names the same way.

One definition, in nwcore (ADR-CORE-003 D2.2). The nwdes catalog binds these rows into its own document when it renders
its module (nwdes.grammar.render_data), so the flag and its meaning are written here and nowhere else. Each refusal id is
the first word of a WHAT line, as nwdes prints it; the verb contract law checks the nwexpress refusal ids against it.
"""

from __future__ import annotations


ROOT_ARGUMENTS: dict[str, dict[str, str]] = {
    "repo_root": {
        "flag": "--repo-root",
        "meaning": "repository root; omitted defaults to the absolute current directory at invocation",
    },
    "project_root": {
        "flag": "--project-root",
        "meaning": "configuration root; omitted defaults to the repository root (--repo-root)",
    },
    "global_config": {
        "flag": "--global-config",
        "meaning": "global destination configuration file; omitted defaults to ~/.nwave/config.json",
    },
}

ROOT_REFUSALS: dict[str, list[str]] = {
    "missing_fact": ["MissingFact", "a required value or input file is absent"],
    "part_invalid": [
        "PartInvalid",
        "a supplied value is outside its declared domain",
    ],
    "configuration_malformed": [
        "ConfigurationMalformed",
        "a read configuration tier is malformed",
    ],
    "handoff_invalid": [
        "HandoffInvalid",
        "a read handoff has invalid structure or facts",
    ],
}
