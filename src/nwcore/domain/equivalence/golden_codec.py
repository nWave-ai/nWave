"""The committed text form of a recorded case: JSON with sorted keys, ASCII escapes, and no timestamps.

Input file bytes are base64 so any byte survives; text streams are JSON strings, so every character survives. Decoding
is total: a text it cannot read is a Finding, never an exception.
"""

from __future__ import annotations

import base64
import binascii
import json
from typing import Any

from nwcore.domain.equivalence.case import build_case
from nwcore.domain.equivalence.finding import Finding
from nwcore.domain.equivalence.golden_case import GoldenCase
from nwcore.domain.equivalence.input_file import InputFile, build_input_file
from nwcore.domain.equivalence.observation import Observation
from nwcore.domain.equivalence.tree_entry import TreeEntry


FORMAT = 1


def encode_golden(golden: GoldenCase) -> str:
    document = {
        "format": FORMAT,
        "masks": list(golden.masks),
        "case": {
            "argv": list(golden.case.argv),
            "stdin": base64.b64encode(golden.case.stdin).decode("ascii"),
            "files": [
                {
                    "path": item.path,
                    "base64": base64.b64encode(item.data).decode("ascii"),
                }
                for item in golden.case.files
            ],
        },
        "observation": {
            "exit_code": golden.observation.exit_code,
            "raised": golden.observation.raised,
            "stdout": golden.observation.stdout,
            "stderr": golden.observation.stderr,
            "tree": [
                {
                    "path": entry.path,
                    "mode": f"{entry.mode:04o}",
                    "sha256": entry.sha256,
                }
                for entry in golden.observation.tree
            ],
        },
    }
    return json.dumps(document, indent=2, sort_keys=True, ensure_ascii=True) + "\n"


def decode_golden(text: str) -> GoldenCase | Finding:
    try:
        return _golden(json.loads(text))
    except (ValueError, KeyError, TypeError, binascii.Error) as error:
        return Finding(
            what=f"the golden text is not a recorded case: {error}",
            why="a replay compares the new code with this recorded case, and a text it cannot read compares nothing",
            how="re-record the case with the recorder, or restore the committed golden file",
        )


def _golden(document: Any) -> GoldenCase | Finding:
    if not isinstance(document, dict) or document["format"] != FORMAT:
        return Finding(
            what=f"the golden format is not {FORMAT}",
            why="the reader knows one format; another number is a different layout",
            how="re-record the case with the recorder of this version",
        )
    files: list[InputFile] = []
    for item in document["case"]["files"]:
        built = build_input_file(
            _text(item["path"]), base64.b64decode(_text(item["base64"]), validate=True)
        )
        if isinstance(built, Finding):
            return built
        files.append(built)
    case = build_case(
        _strings(document["case"]["argv"]),
        base64.b64decode(_text(document["case"]["stdin"]), validate=True),
        files,
    )
    if isinstance(case, Finding):
        return case
    observed = document["observation"]
    observation = Observation(
        exit_code=_int(observed["exit_code"]),
        raised=None if observed["raised"] is None else _text(observed["raised"]),
        stdout=_text(observed["stdout"]),
        stderr=_text(observed["stderr"]),
        tree=tuple(
            TreeEntry(
                _text(entry["path"]),
                int(_text(entry["mode"]), 8),
                _text(entry["sha256"]),
            )
            for entry in observed["tree"]
        ),
    )
    return GoldenCase(case, _strings(document["masks"]), observation)


def _text(value: Any) -> str:
    if not isinstance(value, str):
        raise TypeError(f"expected a text value, found {type(value).__name__}")
    return value


def _strings(value: Any) -> tuple[str, ...]:
    if not isinstance(value, list):
        raise TypeError(f"expected a list of text values, found {type(value).__name__}")
    return tuple(_text(item) for item in value)


def _int(value: Any) -> int:
    if not isinstance(value, int) or isinstance(value, bool):
        raise TypeError(f"expected an integer, found {type(value).__name__}")
    return value
