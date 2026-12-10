"""The document write and read verbs of the nwdes shell: a role hands nwdes a produced document by kind and name, and nwdes
places it at the folder its kind resolves to, or reads it back from there.

ProducedDocument.of and destination_refusal decide, reading nothing. This shell reads the configuration tiers and the
body, asks the destinations owner for the folders, and performs the one effect: the confined write with its printed
report, or the read of the bytes to standard output.
"""

import sys
from pathlib import Path

from nwcore.domain.documents.output import Output
from nwcore.domain.documents.output_kind import OutputKind
from nwcore.domain.documents.output_set import OutputSet
from nwcore.domain.location.common_location_rows import kind_folder_key
from nwcore.result.checks import refuse
from nwcore.result.outcome import Refused
from nwdes.destinations import (
    MANAGED_KINDS,
    configuration_failed,
    document_directory,
    readable_directory,
)
from nwdes.produced_document import ProducedDocument, destination_refusal
from nwdes.shell.ports import Missing, Unreadable
from nwdes.shell.verb_support import _document_ports, _emit, _refusal


def _document_content(args):
    """Write or read one produced document; every refusal names what, why and how and leaves the filesystem unchanged."""
    if args.kind is None:
        return _refusal(
            refuse(
                "MissingFact: --kind",
                "a document is placed by its kind, and the request names none",
                "pass --kind with one of the kinds the location table declares, for example research",
            ).defects
        )
    decided = ProducedDocument.of(args.kind, args.name or "", args.feature, args.epic)
    if isinstance(decided, Refused):
        return _refusal(decided.defects)
    document = decided.value
    ports = _document_ports(args)
    tiers = _tiers(ports, document)
    defects = tuple(defect for tier in tiers for defect in tier.defects)
    if defects or configuration_failed(tiers):
        return _refusal(defects or _malformed_tiers().defects)
    folder = _folder(tiers, document)
    if folder is None:
        # A refused folder key always carries its defect in its tier, refused above: reaching this line is a broken
        # invariant of the reader, not a state a user can make.
        raise RuntimeError(
            f"the folder of kind {document.kind!r} is unresolved with no configuration defect; "
            f"the reader reports a refused {kind_folder_key(document.kind)} as a defect"
        )
    place = document.place(folder)
    managed = {kind: document_directory(tiers, kind) for kind in MANAGED_KINDS}
    refused = destination_refusal(place, managed, document_directory(tiers, "adr"))
    if isinstance(refused, Refused):
        return _refusal(refused.defects)
    if args.action == "read":
        return _read(args, ports, place, document)
    return _write(args, ports, place)


def _malformed_tiers():
    return refuse(
        "ConfigurationMalformed",
        "A configuration tier that sets a document key is unusable.",
        "Repair the named key in ROOT/.nwave/config.json, then rerun the same nwdes document command.",
    )


def _tiers(ports, document):
    """The global and repository tiers, and the tier of the feature or epic the document belongs to."""
    tiers = tuple(ports.configuration(tier, None) for tier in ("global", "repository"))
    if document.scope is None:
        return tiers
    return (*tiers, ports.configuration(document.scope.kind.lower(), document.scope))


def _folder(tiers, document):
    """The folder the kind resolves to: the scope folder of a feature or epic, else the kind's folder."""
    if document.scope is None:
        return document_directory(tiers, document.kind)
    return readable_directory(tiers, document.scope)


def _write(args, ports, place):
    confined = ports.confinement((place,))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    body = _body(args)
    if isinstance(body, Refused):
        return _refusal(body.defects)
    return _emit(ports, OutputSet((Output(OutputKind.Markdown, place, body),))) or 0


def _read(args, ports, place, document):
    confined = ports.confinement((place,))
    if isinstance(confined, Refused):
        return _refusal(confined.defects)
    found = ports.file(str(Path(args.repo_root) / place))
    if isinstance(found, Missing):
        return _refusal(
            refuse(
                f"MissingFact: {place}",
                f"no {document.kind} document named {document.name.text!r} is written at this place, so there is no "
                "document to read",
                f"write it first with nwdes document write --kind {document.kind} --name {document.name.text} "
                "--body-file PATH",
            ).defects
        )
    if isinstance(found, Unreadable):
        return _refusal(
            refuse(
                f"InputUnreadable: {place}",
                found.reason,
                "Make the document readable, then rerun the same nwdes document read command.",
            ).defects
        )
    sys.stdout.flush()
    sys.stdout.buffer.write(found)
    sys.stdout.buffer.flush()
    return 0


def _body(args):
    """The bytes of the document: from --body-file, else from standard input; an empty body is refused as missing."""
    if args.body_file is not None:
        try:
            data = Path(args.body_file).read_bytes()
        except OSError as error:
            return refuse(
                f"InputUnreadable: {args.body_file}",
                str(error),
                "pass --body-file with a readable file, or give the body on standard input",
            )
    elif sys.stdin is None or sys.stdin.isatty():
        data = b""
    else:
        data = sys.stdin.buffer.read()
    if data == b"":
        return refuse(
            "MissingFact: --body-file or standard input",
            "the document has no bytes; a produced document is written with its body",
            "pass --body-file PATH, or pipe the body on standard input, then rerun the same nwdes document write command",
        )
    return data
