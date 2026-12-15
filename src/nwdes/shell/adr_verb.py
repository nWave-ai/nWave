"""The adr verb of the nwdes shell: ratify one Proposed ADR of the project register."""

import time

from nwcore.domain.documents.adr.already_accepted import AlreadyAccepted
from nwcore.domain.documents.adr.ratified_at import RatifiedAt
from nwcore.domain.documents.adr.ratifier import Ratifier
from nwcore.domain.documents.adr.ratify import ratify_adr
from nwcore.domain.documents.adr.select_entry import select_adr_entry
from nwcore.domain.documents.output_set import OutputSet
from nwcore.result.defect import Defect
from nwcore.result.outcome import Refused
from nwdes import documents, handoff
from nwdes.destinations import document_directory
from nwdes.shell.ports import Unreadable
from nwdes.shell.verb_support import _document_ports, _emit, _refusal


def _adr(args):
    """Ratify one Proposed ADR of the project register; only its status line changes."""
    ports = _document_ports(args)
    scope = handoff.build_scope("Project").value
    tiers = tuple(ports.configuration(kind, scope) for kind in ("global", "repository"))
    directory = document_directory(tiers, "adr")
    if not isinstance(directory, str):
        return _refusal(
            (
                Defect(
                    "ConfigurationMalformed: adr.directory",
                    "The adr.directory setting of a read configuration tier is malformed.",
                    "Repair adr.directory in ROOT/.nwave/config.json, then rerun nwdes adr accept.",
                ),
            )
        )
    confined = ports.confinement((directory,))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    register = ports.register(directory)
    if isinstance(register, Unreadable):
        return _refusal(
            (
                Defect(
                    "InputUnreadable: " + register.path,
                    register.reason,
                    "Make the ADR directory readable before retrying nwdes adr accept.",
                ),
            )
        )
    if isinstance(register, Refused):
        return _refusal(register.defects)
    ratifier = Ratifier.of(args.by, documents.ADR_SPECS.wording)
    if isinstance(ratifier, Refused):
        return _refusal(ratifier.defects)
    selected = select_adr_entry(
        register.value, args.key, directory, documents.ADR_SPECS.wording
    )
    if isinstance(selected, Refused):
        return _refusal(selected.defects)
    entry = selected.value
    confined = ports.confinement((directory + "/" + entry.path,))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    decided = ratify_adr(entry, ratifier.value, RatifiedAt(int(time.time())), directory)
    if isinstance(decided, Refused):
        return _refusal(decided.defects)
    outcome = decided.value
    if isinstance(outcome, AlreadyAccepted):
        print("UNCHANGED", outcome.path, "(already Accepted)")
        return 0
    return _emit(ports, OutputSet(outcome.outputs)) or 0
