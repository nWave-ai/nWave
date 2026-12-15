"""The document write plan of the engine: the outputs of a step, the writes they plan, and the state after a plan.

Pure: no module here reads or writes a file. The shell carries a plan out; the plan decides what to write. Each name is imported
from its defining module.
"""
