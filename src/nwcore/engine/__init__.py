"""The record engine: the one place where a step answer is admitted, checked and appended under the journal lock.

The engine imports the nwcore leaves only. The caller supplies its ports: the journal, the clock, the one check and the
view a record reads under the lock. The caller renders the refusal payloads the engine hands back.
"""
