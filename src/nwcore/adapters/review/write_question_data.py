"""The developer's command that regenerates src/nwcore/review/questions_data.py from src/nwcore/review/questions.toml.

    python -m nwcore.adapters.review.write_question_data           writes the module
    python -m nwcore.adapters.review.write_question_data --check   exits 1, naming the cause, when the module differs

The rendering is pure (nwcore.review.render_question_data). This shell reads the source and writes the module, and nothing else.
"""

from __future__ import annotations

import sys
from pathlib import Path

from nwcore.cli.refusal import refusal_text
from nwcore.result.outcome import Refused
from nwcore.review.render_question_data import (
    DATA_COMMAND,
    DATA_MODULE,
    DATA_SOURCE,
    render_question_data,
)


REVIEW = Path(__file__).resolve().parents[2] / "review"
SOURCE = REVIEW / "questions.toml"
MODULE = REVIEW / "questions_data.py"


def _report(what: str, why: str, how: str) -> int:
    sys.stderr.write(refusal_text(what, why, how, one_line=True))
    return 1


def main(argv: list[str]) -> int:
    try:
        text = SOURCE.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return _report(
            f"{DATA_SOURCE} cannot be read ({error})",
            "the generated module is rendered from that file alone",
            f"restore {DATA_SOURCE}, then run {DATA_COMMAND}",
        )
    rendered = render_question_data(text)
    if isinstance(rendered, Refused):
        for defect in rendered.defects:
            sys.stderr.write(
                refusal_text(defect.what, defect.why, defect.how, one_line=True)
            )
        return 1
    if "--check" in argv:
        committed = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
        if committed != rendered.value:
            return _report(
                f"{DATA_MODULE} differs from the module rendered from {DATA_SOURCE}",
                "the reader binds only the committed module, so a source edit that is not regenerated is invisible to it",
                f"run {DATA_COMMAND} and commit both files",
            )
        return 0
    MODULE.write_text(rendered.value, encoding="utf-8")
    sys.stdout.write(f"WROTE {DATA_MODULE}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
