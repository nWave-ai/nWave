"""The append-only record journal: records, the journal value, its two files and the errors of its operations.

The package is pure: it knows records and files, not steps. A step id is an opaque string, and the names of the
two files belong to the caller (a JournalFiles value). The store is nwcore.adapters.journal; the session is
nwcore.application.journal.
"""
