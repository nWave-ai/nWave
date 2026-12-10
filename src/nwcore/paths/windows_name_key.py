"""The letter-case key of a Windows name: one upper-case character for one character, as NTFS folds it, approximately."""

from __future__ import annotations


def windows_name_key(name):
    """The letter-case key of a Windows name: each character is replaced by its own upper-case form, and a character
    whose upper-case form is longer than one character keeps itself. The key has the length of the name, so a folder
    whose name differs in length (STRASSE for straße) can never share its key. This is the simple one-to-one upper-case
    mapping, an approximation of the NTFS upper-case table, which this code does not reproduce."""
    return "".join(_one_for_one(character) for character in name)


# Observed on a real Windows runner (t-0463): NTFS names these lower-case characters different files from the upper-case
# form the simple mapping gives them (dotless i from I, final sigma from sigma and capital sigma, the Georgian lower form
# from Mtavruli). They keep themselves in the key. Other characters keep the simple mapping, which is not observed to
# disagree with NTFS.
_KEPT_AS_WRITTEN = frozenset(("\u0131", "\u03c2", "\u10d0"))


def _one_for_one(character):
    if character in _KEPT_AS_WRITTEN:
        return character
    upper = character.upper()
    return upper if len(upper) == 1 else character
