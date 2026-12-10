"""The lane engine shared by nwexpress, nwdes and nwwork.

The pure decisions over a delivery lane (branch admission, reclaim blockers, commit-hook state, source hooks) are
modules that read no file, process, clock or environment. The git and hook effects live in nwcore.adapters.lane, which
is the only place that imports nwcore.git.
"""
