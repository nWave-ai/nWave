"""The pure generator of the question data module: questions.toml text in, the frozen module text out (ADR-CORE-003 D3).

The source is read first by read_questions, so a source that does not decode into a valid catalog is refused and never
frozen. The module is then rendered by the one nwcore generator (render_catalog_module) with the title of this catalog.
Byte for byte the same text gives the same module, so the drift law compares the committed module with a rendering in memory.
"""

from __future__ import annotations

import tomllib

from nwcore.domain.command_catalog.render_module import render_catalog_module
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built, Refused
from nwcore.review.read_questions import read_questions


DATA_SOURCE = "src/nwcore/review/questions.toml"
DATA_MODULE = "src/nwcore/review/questions_data.py"
DATA_COMMAND = "python -m nwcore.adapters.review.write_question_data"
_TITLE = "review question catalog"


def render_question_data(toml_text: str) -> Built[str] | Refused:
    try:
        document = tomllib.loads(toml_text)
    except tomllib.TOMLDecodeError as error:
        return refuse(
            f"ConfigurationMalformed: {DATA_SOURCE} is not valid TOML",
            str(error),
            f"correct the syntax in {DATA_SOURCE}, then run `{DATA_COMMAND}`",
        )
    read = read_questions(document)
    if isinstance(read, Refused):
        return read
    return render_catalog_module(
        toml_text,
        source=DATA_SOURCE,
        regenerate=DATA_COMMAND,
        title=_TITLE,
    )
