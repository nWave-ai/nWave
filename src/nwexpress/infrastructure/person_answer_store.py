"""Keeps the person's answers to the pauses of a run, in the order given, each with its text and author.

The store is a StateStorePort (nwcore.ports.state_store_port): read returns the answers, apply appends one answer and returns
the answers after it. The bytes are the ones the store wrote before the port: one JSON document, rewritten atomically.
"""

from __future__ import annotations

from nwcore.adapters.storage.atomic_json import read_json, write_json
from nwexpress.domain.person_answer import PersonAnswer
from nwexpress.infrastructure.workspace import Workspace


class PersonAnswerStore:
    def __init__(self, workspace: Workspace) -> None:
        self._path = workspace.answers_path

    def read(self) -> tuple[PersonAnswer, ...]:
        document = read_json(self._path)
        if document is None:
            return ()
        return tuple(PersonAnswer.from_dict(item) for item in document["answers"])

    def apply(self, answer: PersonAnswer) -> tuple[PersonAnswer, ...]:
        write_json(
            self._path,
            {"answers": [item.to_dict() for item in [*self.read(), answer]]},
        )
        return self.read()
