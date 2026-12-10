"""The developer's command that regenerates src/nwdes/grammar_data.py from src/nwdes/grammar.toml.

    python -m nwdes.shell.generate_grammar_data           writes the module
    python -m nwdes.shell.generate_grammar_data --check   exits 1, naming the cause, when the module differs

The rendering is pure (nwdes.grammar.render_data). This shell reads the source and writes the module, and nothing else.
"""

from __future__ import annotations

import sys
from pathlib import Path

from nwcore.cli.refusal import refusal_text
from nwcore.result.outcome import Refused
from nwdes import grammar


PACKAGE = Path(__file__).resolve().parents[1]
SOURCE = PACKAGE / "grammar.toml"
MODULE = PACKAGE / "grammar_data.py"


def _report(what: str, why: str, how: str) -> int:
    sys.stderr.write(refusal_text(what, why, how, one_line=True))
    return 1


def main(argv: list[str]) -> int:
    try:
        text = SOURCE.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return _report(
            f"{grammar.DATA_SOURCE} cannot be read ({error})",
            "the generated module is rendered from that file alone",
            f"restore {grammar.DATA_SOURCE}, then run {grammar.DATA_COMMAND}",
        )
    rendered = grammar.render_data(text)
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
                f"{grammar.DATA_MODULE} differs from the module rendered from {grammar.DATA_SOURCE}",
                "the parser and the help read only the committed module, so a source edit that is not "
                "regenerated is invisible to them",
                f"run {grammar.DATA_COMMAND} and commit both files",
            )
        return 0
    MODULE.write_text(rendered.value, encoding="utf-8")
    sys.stdout.write(f"WROTE {grammar.DATA_MODULE}\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
