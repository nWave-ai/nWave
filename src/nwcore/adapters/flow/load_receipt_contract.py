"""Loads the contract of one receipt store from its flow pack folder, reading the entry file through the read-file port.

The pack is read with the kinds of the core registry and an empty vocabulary: a receipt row names no predicate, core, judge or
derivation. The pure reading of the loaded flow is nwcore.domain.flow.receipt_contract_of.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from nwcore.adapters.flow.flow_pack_source import FlowPackSource
from nwcore.domain.flow.receipt_contract_of import receipt_contract_of
from nwcore.domain.flow.vocabulary import Vocabulary
from nwcore.mode.kind_registry import CORE_KINDS
from nwcore.result.outcome import Refused


if TYPE_CHECKING:
    from nwcore.domain.receipt.receipt_contract import ReceiptContract
    from nwcore.domain.receipt.receipt_rules import ReceiptRules
    from nwcore.ports.read_file_port import ReadFilePort
    from nwcore.result.outcome import Built


def load_receipt_contract(
    folder: str,
    reader: ReadFilePort,
    receipt_id: str,
    rules: ReceiptRules,
) -> Built[ReceiptContract] | Refused:
    loaded = FlowPackSource(folder, reader).load(CORE_KINDS, Vocabulary())
    if isinstance(loaded, Refused):
        return loaded
    return receipt_contract_of(loaded.value, receipt_id, rules)
