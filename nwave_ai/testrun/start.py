"""The one start of the test queue, for ``python -m nwave_ai.testrun`` and for ``nwave-ai tests``.

``admit`` makes nwcore importable from the checkout the package lives in, when nothing importable provides it;
``run`` refuses with what, why and how when nwcore is still missing, or hands the arguments to the queue. The queue
modules import nwcore, so they load only after admission. Both entries call ``run``; the package import calls
``admit`` for every other importer.
"""

from __future__ import annotations

import importlib.util
import sys
from pathlib import Path

from nwave_ai.testrun.nwcore_admission import (
    AddSourceFolder,
    Admission,
    RefuseMissingNwcore,
    decide,
)
from nwave_ai.testrun.refusal import EXIT_REFUSED


def admit() -> Admission:
    """Apply the admission of this checkout's nwcore to the import path; a second call changes nothing."""
    package_root = Path(__file__).resolve().parents[2]
    folder = package_root / "src"
    decision = decide(
        importable=importlib.util.find_spec("nwcore") is not None,
        folder=folder,
        holds_nwcore=(folder / "nwcore" / "__init__.py").is_file(),
    )
    if isinstance(decision, AddSourceFolder):
        sys.path.append(str(decision.folder))
    return decision


def run(argv: list[str]) -> int:
    """Run ``nwave-ai tests ARGV``: refuse when nwcore is missing, else run the queue; return the exit code."""
    decision = admit()
    if isinstance(decision, RefuseMissingNwcore):
        decision.refusal.print_to(sys.stderr)
        return EXIT_REFUSED
    from nwave_ai.testrun.cli import main as queue_main

    return queue_main(argv)
