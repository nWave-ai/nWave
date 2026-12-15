"""Blind admission of a recorded step: the raw parse, the submission it yields, and the decision against a declaration.

The package knows no schema and no environment: the caller builds the StepDeclaration from its own description of a
step and passes it in. It depends on the standard library and on the nwcore result algebra only.

The names below load on first use, so importing one submodule does not load the others with it.
"""

from importlib import import_module


__all__ = [
    "BlindParse",
    "DefectKind",
    "FieldDeclaration",
    "FieldDefect",
    "StepDeclaration",
    "Submission",
    "admit",
]

_HOME = {
    "BlindParse": "blind_parse",
    "DefectKind": "defect_kind",
    "FieldDeclaration": "field_declaration",
    "FieldDefect": "field_defect",
    "StepDeclaration": "step_declaration",
    "Submission": "submission",
    "admit": "record_admission",
}


def __getattr__(name: str):
    module = _HOME.get(name)
    if module is None:
        raise AttributeError(f"module 'nwcore.admission' has no attribute {name!r}")
    value = getattr(import_module(f"nwcore.admission.{module}"), name)
    globals()[name] = value
    return value


def __dir__() -> list[str]:
    return sorted({*globals(), *__all__})
