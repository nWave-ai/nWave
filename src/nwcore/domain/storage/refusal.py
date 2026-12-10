"""A storage decision that cannot be made because the settings it reads are unusable: WHAT, WHY and HOW.

The caller turns it into its own refusal; the words are the storage reader's, so every caller says the same thing.
"""

from __future__ import annotations


class StorageSettingsRefused(Exception):
    def __init__(self, what: str, why: str, how: str) -> None:
        super().__init__(what)
        self.what = what
        self.why = why
        self.how = how
