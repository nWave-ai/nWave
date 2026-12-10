"""One message of an edge matrix: 'MSG id | input | what | why | how | test=TEST_ID', or 'MSG0 | none: reason'."""

from __future__ import annotations

import re

from nwexpress.domain.contract_text import ContractText


class MessageItem:
    SHAPE = "MSG id | input | what | why | how | test=TEST_ID"
    EXAMPLE = "MSG1 | greet('Ann') | the greeting is 'Hello, Ann!' | a user is greeted by name | the function returns the greeting | test=test_greet_by_name"
    NONE_ID = "MSG0"
    _ID = re.compile(r"MSG\d+")
    _TEST = re.compile(r"[A-Za-z_]\w*")

    def __init__(
        self, identifier: str, test: str | None, none_reason: str | None
    ) -> None:
        self.identifier = identifier
        self.test = test
        self.none_reason = none_reason

    @classmethod
    def parse(cls, item: str, none_minimum: int) -> MessageItem:
        reason = ContractText.none_reason(item, cls.NONE_ID, none_minimum)
        if reason is not None:
            return cls(cls.NONE_ID, None, reason)
        identifier = item.split("|", 1)[0].strip()
        if not cls._ID.fullmatch(identifier):
            raise ValueError(f"the id must be MSG followed by a number; {cls.SHAPE}")
        parts = ContractText.parts(item, 6, cls.SHAPE)
        test = ContractText.keyed(parts[5], "test")
        if not cls._TEST.fullmatch(test):
            raise ValueError("the test is a test function name, written 'test=TEST_ID'")
        return cls(parts[0], test, None)

    @classmethod
    def malformed(cls, items: list[str], none_minimum: int) -> tuple[str, ...]:
        """The items that are not in the message form, in the order given."""
        return tuple(item for item in items if not cls._well_formed(item, none_minimum))

    @classmethod
    def repair(cls, item: str) -> str:
        """The item's printed repair: its MSG id as written, every other part a placeholder."""
        identifier = item.split("|", 1)[0].strip()
        kept = identifier if cls._ID.fullmatch(identifier) else "<MSG id>"
        return f"{kept} | <input> | <what> | <why> | <how> | test=<test name>"

    @classmethod
    def _well_formed(cls, item: str, none_minimum: int) -> bool:
        try:
            cls.parse(item, none_minimum)
        except ValueError:
            return False
        return True
