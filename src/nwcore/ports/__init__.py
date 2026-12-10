"""The protocols of the closed effect names that are not declared in nwcore.checks, and the values their operations return.

Each protocol is one module with one type. A default adapter in nwcore.adapters satisfies it by shape; a wrapper may pass
its own adapter instead. The engine takes a port as an argument and never imports an adapter. The protocols of the two
names that already had one (RUN_COMMAND and PARSE_JUNIT) stay in nwcore.checks.
"""
