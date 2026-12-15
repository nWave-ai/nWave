"""The developer's command that regenerates the nwexpress wording modules from their sources.

    python -m nwexpress.infrastructure.generate_wording           writes every module
    python -m nwexpress.infrastructure.generate_wording --check   exits 1, naming the cause, when a module differs

The rendering is pure (nwexpress.domain.wording_render). This shell reads the sources and writes the modules, and nothing else.
"""

from __future__ import annotations

import sys
from pathlib import Path

from nwcore.cli.refusal import refusal_text
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.wording_render import (
    COMMAND,
    LAYERS,
    module_name,
    render_wording,
    source_name,
)


TOOL = Path(__file__).resolve().parents[1]
SOURCES = TOOL / "wording"
CONFIGURATION = Path(__file__).resolve().parents[1] / "configuration"


def _report(what: str, why: str, how: str) -> None:
    sys.stderr.write(refusal_text(what, why, how, one_line=True))


def main(argv: list[str]) -> int:
    status = 0
    for layer in LAYERS:
        source = SOURCES / source_name(layer)
        module = CONFIGURATION / module_name(layer)
        try:
            text = source.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError) as error:
            _report(
                f"{source_name(layer)} cannot be read ({error})",
                "the generated module is rendered from that file alone",
                f"restore the source of the {layer} wording, then run {COMMAND}",
            )
            status = 1
            continue
        try:
            rendered = render_wording(layer, text)
        except Refusal as refusal:
            _report(
                f"{refusal.refusal_id}: {refusal.what}", refusal.why, refusal.how or ""
            )
            status = 1
            continue
        if "--check" in argv:
            committed = module.read_text(encoding="utf-8") if module.exists() else ""
            if committed != rendered:
                _report(
                    f"{module.name} differs from the module rendered from {source.name}",
                    "the domain code reads only the committed module, so a source edit that is not regenerated is invisible to it",
                    f"run {COMMAND} and commit both files",
                )
                status = 1
            continue
        module.write_text(rendered, encoding="utf-8")
        sys.stdout.write(f"WROTE {module.name}\n")
    return status


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
