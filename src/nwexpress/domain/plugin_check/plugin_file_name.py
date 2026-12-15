"""The name of a file of a plugin: the one rule every plugin file name passes, whether the plugin is checked, installed or loaded.

A name is between 1 and 100 characters over A-Z, a-z, 0-9, dot, underscore and hyphen; it starts with a letter or digit; it does
not end with a dot; and its stem is not a Windows reserved device name, with or without an extension. A refused name yields one
defect, the first rule it breaks, so the author sees each name once.
"""

from __future__ import annotations

import string

from nwexpress.domain.manifest_defect import ManifestDefect
from nwexpress.domain.plugin_check.shown_name import shown_name


MAX_LENGTH = 100
ALPHABET = frozenset(string.ascii_letters + string.digits + "._-")
LEADING = frozenset(string.ascii_letters + string.digits)
RESERVED_DEVICES = frozenset(
    {
        "CON",
        "PRN",
        "AUX",
        "NUL",
        *(f"COM{number}" for number in range(1, 10)),
        *(f"LPT{number}" for number in range(1, 10)),
    }
)


def file_name_defect(name: str) -> ManifestDefect | None:
    """The defect of a file name the rule refuses, or None when the rule accepts it.

    A name with slashes is a relative path of a skills pack (skills/NAME/FILE): the rule judges each segment, and the first
    segment it refuses names the defect.
    """
    if "/" in name:
        return next(
            (
                defect
                for segment in name.split("/")
                if (defect := file_name_defect(segment)) is not None
            ),
            None,
        )
    stem = name.split(".", 1)[0].upper()
    if not 1 <= len(name) <= MAX_LENGTH:
        return _refused(
            name, f"has {len(name)} characters, not between 1 and {MAX_LENGTH}"
        )
    if not set(name) <= ALPHABET:
        return _refused(
            name, "holds a character outside A-Z, a-z, 0-9, dot, underscore and hyphen"
        )
    if name[0] not in LEADING:
        return _refused(name, "does not start with a letter or digit")
    if name.endswith("."):
        return _refused(name, "ends with a dot")
    if stem in RESERVED_DEVICES:
        return _refused(
            name,
            f"is named {stem}, a Windows device name that no platform can carry as a file",
        )
    return None


def _refused(name: str, problem: str) -> ManifestDefect:
    return ManifestDefect(
        what=f"the file name '{shown_name(name)}' {problem}",
        why="a plugin is shared as files, and a name one platform cannot carry leaves the plugin broken on that platform",
        how=f"rename the file to 1 to {MAX_LENGTH} letters, digits, dots, underscores or hyphens, starting with a letter or digit, not ending with a dot, and not named as a Windows device (CON, PRN, AUX, NUL, COM1 to COM9, LPT1 to LPT9)",
    )
