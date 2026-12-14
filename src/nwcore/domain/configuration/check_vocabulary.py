"""The closed vocabulary of configuration checks: the only names a key row may give as its check (ADR-CORE-003 D1.1).

The vocabulary is a fixed mapping, so a row names a check that nwcore holds and no row brings its own function. Adding a
check is a change to this module and its family module, never to a tool.
"""

from types import MappingProxyType

from nwcore.domain.configuration.check_spec import CheckSpec
from nwcore.domain.configuration.checks.documents import (
    container_folder,
    document_root,
    html_flag,
    protected_folders,
    readable_brief,
)
from nwcore.domain.configuration.checks.examine import examine_level
from nwcore.domain.configuration.checks.folders import absolute_folder
from nwcore.domain.configuration.checks.lanes import (
    lanes_root_check,
    open_limit_check,
    pattern_list,
    trunk_branch,
)
from nwcore.domain.configuration.checks.public_paths import public_paths
from nwcore.domain.configuration.checks.review import review_choice, review_rounds
from nwcore.domain.configuration.checks.runtime import jev_consent, model_runtime
from nwcore.domain.configuration.checks.sizes import size_list


VOCABULARY = MappingProxyType(
    {
        spec.name: spec
        for spec in (
            CheckSpec("trunk_branch", trunk_branch),
            CheckSpec("lanes_root", lanes_root_check),
            CheckSpec("pattern_list", pattern_list),
            CheckSpec("open_limit", open_limit_check),
            CheckSpec("review_rounds", review_rounds, limits="review"),
            CheckSpec("size_list", size_list),
            CheckSpec("review_choice", review_choice),
            CheckSpec("examine_level", examine_level, limits="examine"),
            CheckSpec("public_paths", public_paths),
            CheckSpec("readable_brief", readable_brief),
            CheckSpec("html_flag", html_flag),
            CheckSpec("document_root", document_root),
            CheckSpec("container_folder", container_folder),
            CheckSpec("protected_folders", protected_folders),
            CheckSpec("runtime_roles", model_runtime),
            CheckSpec("jev_consent", jev_consent),
            CheckSpec("absolute_folder", absolute_folder),
        )
    }
)
