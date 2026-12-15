"""The one display of text taken from a plugin file in a message: printable characters as they are, every other character escaped.

Every message that carries text from a plugin file goes through shown_name: a file or entry name, a flow's check name, a rows value,
a manifest value or key, and the defect text that a plugin reader hands back. A name or value with a newline shows as backslash n, so
one defect is always one WHAT, WHY, HOW line. shown_defect applies shown_name to the three parts of a defect, which is where defects
leave the check and the loader. The function is idempotent: escaped text has no non-printable character left to escape.
"""

from __future__ import annotations

from nwexpress.domain.manifest_defect import ManifestDefect


def shown_name(text: str) -> str:
    return "".join(char if char.isprintable() else repr(char)[1:-1] for char in text)


def shown_defect(defect: ManifestDefect) -> ManifestDefect:
    return ManifestDefect(
        what=shown_name(defect.what),
        why=shown_name(defect.why),
        how=shown_name(defect.how),
    )
