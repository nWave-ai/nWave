"""The flow pack of api = 2: its tables as frozen values, the pure reader that builds them from TOML bytes, and the lowering
of a step field to a schema leaf.

Pure: no module here reads a file, a clock, the environment or a process. The bytes come from an adapter at the composition
root, and the names a table cell may use come from a Vocabulary the composition root registers.
"""
