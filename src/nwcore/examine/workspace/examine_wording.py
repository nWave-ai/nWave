"""The wording an examine tool gives the workspace: its file names, its role and command text, and its notes.

The engine decides which refusal applies and what it carries; the tool supplies how each one reads, so the engine
names no role, step or command of its own.
"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class ExamineWording:
    """Every tool-owned name and sentence a workspace refusal or note carries."""

    python_manifest: str
    declaration_file: str
    actor: str
    prompt: str
    probe_prefix: str
    windows_guarantee: str
    during_run: str
    copy_then_examine: str
    no_declaration_title: str
    no_declaration_why: str
    no_descriptor_walk_how: str
    probe_refusal: str
    probe_admission: str
    probe_refused_how: str
    read_refusal: str
    read_admission: str
    read_refused_how: str
    contaminated_how: str
    longer_level_command: str
    configuration_file: str
    public_key: str
    default_public_folders: tuple[str, ...]
    public_declaration_example: str
    suite_command: str
    approve_command: str
