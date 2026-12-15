"""The architecture decision record engine: the register of ADR files, their numbering, ratification and the draft operations.

Pure: every function takes the file bytes, rows and specs it needs and returns a value or a refusal. The tool injects
the row Specs and its wording through AdrSpecs and AdrWording; no name of a step, role or command is written here.
Each name is imported from its defining module.
"""
