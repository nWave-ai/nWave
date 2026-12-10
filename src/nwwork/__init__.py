"""The work record: planning facts per feature, and the state derived from them and from git.

The pure core is nwwork.domain and nwwork.application: total functions over immutable values.
Every effect (git, the store, the configuration files, the clock) lives in nwwork.shell.
The package imports nwcore and the standard library only.
"""
