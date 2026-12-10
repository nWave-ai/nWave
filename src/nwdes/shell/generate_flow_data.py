"""The developer's command that regenerates src/nwdes/flow_data.py from src/nwdes/flow/flow.toml.

    python -m nwdes.shell.generate_flow_data           writes the module
    python -m nwdes.shell.generate_flow_data --check   exits 1, naming the cause, when the module differs

The rendering is pure (nwdes.projection.flow_module.render_module). This shell reads the source and writes the module, and
nothing else.
"""

from __future__ import annotations

import sys
from pathlib import Path

from nwcore.cli.refusal import refusal_text
from nwdes.projection.flow_module import render_module


PACKAGE = Path(__file__).resolve().parents[1]
SOURCE = PACKAGE / "flow" / "flow.toml"
MODULE = PACKAGE / "flow_data.py"
COMMAND = "python -m nwdes.shell.generate_flow_data"


def _report(what: str, why: str, how: str) -> int:
    sys.stderr.write(refusal_text(what, why, how, one_line=True))
    return 1


def main(argv: list[str]) -> int:
    try:
        text = SOURCE.read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        return _report(
            f"src/nwdes/flow/flow.toml cannot be read ({error})",
            "the generated module is rendered from that file alone",
            f"restore src/nwdes/flow/flow.toml, then run {COMMAND}",
        )
    rendered = render_module(text)
    if "--check" in argv:
        committed = MODULE.read_text(encoding="utf-8") if MODULE.exists() else ""
        if committed != rendered:
            return _report(
                "src/nwdes/flow_data.py differs from the module rendered from src/nwdes/flow/flow.toml",
                "the projections read only the committed module, so a source edit that is not regenerated is invisible to them",
                f"run {COMMAND} and commit both files",
            )
        return 0
    MODULE.write_text(rendered, encoding="utf-8")
    sys.stdout.write("WROTE src/nwdes/flow_data.py\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
