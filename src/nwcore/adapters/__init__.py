"""The default adapters of the closed effect names: git, the file system, the clock and the process runner.

A composition root (a generic entry point or a wrapper) imports this package and passes the adapters to the engine. No kind
and no engine module imports it, and nwcore.git is the only other module that starts git. A wrapper may replace any adapter
with its own that satisfies the same protocol.
"""
