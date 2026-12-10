"""Pure decisions over one examination scope's records: the key of a scope, the names of its record files and the discard gate."""

import hashlib


def scope_key(resolved_handoff):
    """The key of a scope, from the handoff path already resolved by the caller."""
    return hashlib.sha256(resolved_handoff.encode("utf-8")).hexdigest()


def record_name(key, workspace_name):
    return key + "-" + workspace_name + ".json"


def record_glob(key):
    return key + "-*.json"


def discard_refusal(is_symlink, names):
    """Discard gate: the reason to keep a workspace, or None when its top level is exactly public and scratch.

    The caller reads the workspace's facts and passes them in; this decision performs no effect.
    """
    if is_symlink:
        return "it is a symbolic link"
    if sorted(names) != ["public", "scratch"]:
        return "its top level is not exactly public and scratch"
    return None
