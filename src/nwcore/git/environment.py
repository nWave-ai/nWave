"""The environment git may see: every name of the mapping the caller gives, except the names that start with GIT_."""

from collections.abc import Mapping


def without_git_variables(environ: Mapping[str, str]) -> dict[str, str]:
    return {
        name: value for name, value in environ.items() if not name.startswith("GIT_")
    }
