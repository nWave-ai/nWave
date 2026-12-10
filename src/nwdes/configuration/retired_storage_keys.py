"""The storage keys the delivery tools wrote before they became common storage keys, each with the key that replaces it.

The storage keys were unreleased under the old spelling. Every tool that reads the storage section passes this table, so a
repository or global file that still holds an old name is refused with the new one and its value is never silently ignored.
This module is the one declaration of the table; the storage reader and the three tools that read the section import it.
"""

RETIRED_STORAGE_KEYS = (
    ("nwexpress.storage.min_free_gib", "storage.min_free_gib"),
    ("nwexpress.storage.forbidden_filesystems", "storage.forbidden_filesystems"),
    ("nwexpress.storage.forbidden_sources", "storage.forbidden_sources"),
)
