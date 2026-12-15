"""The pre-feature tree with the change's declared test files copied over it. A RED run and a probe case both run on this
tree, so both judge the tests the change adds against the code before the change.

A declared test file that already exists on the base commit and holds every mapped test name is not copied over when the
change touches no code path beside the declared tests and the delivery's generated decision folder (the tool's own decision
files; nothing else under docs is exempt): the base
version runs, so the red of a fix that only repairs a stale test is that base version failing on the pre-feature tree. Any
other declared file is copied over the tree as before. A change that touches code is judged on the candidate's tests, and a
passing test there is refused by the RED judge. The check reads the working tree at the time of the RED: a code change written
after the RED is recorded is not seen by it (a stated residual, see the evidence).

The caller's materializer makes the tree for the length of the with-block. A RED run keeps the archive of the base
commit; a probe makes the tree a linked worktree, so that the delivery-root admission accepts it. What it proves: the
tree holds the pre-feature code and exactly the declared test files that exist in the working tree. What it does not
prove: that the declared list is complete; the oracle author declares the files, and the review checks them.
"""

from __future__ import annotations

import shutil
from collections.abc import Callable, Iterable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path, PurePosixPath

from nwcore.junit.test_name import TestName
from nwexpress.domain.baseline import Baseline
from nwexpress.domain.declared_path import DeclaredPath
from nwexpress.domain.prefeature_copy import location
from nwexpress.infrastructure.prefeature_tree import (
    holds_every_name,
    materialized_tree,
    production_changed,
)


Materialize = Callable[[Baseline, Path], AbstractContextManager[Path]]


def _relative_folder(root: Path, folder: Path | None) -> str:
    """The folder as a repository-relative POSIX path; empty when none is given or it lies outside the root."""
    if folder is None:
        return ""
    try:
        return PurePosixPath(folder.relative_to(root)).as_posix()
    except ValueError:
        return ""


class RedTree:
    """Builds the overlay tree in the workspace directory for one run; the tree is removed once the step is recorded."""

    def __init__(
        self,
        baseline: Baseline,
        workspace_directory: Path,
        materialize: Materialize = materialized_tree,
    ) -> None:
        self._baseline = baseline
        self._directory = location(workspace_directory)
        self._materialize = materialize

    @contextmanager
    def built(
        self,
        root: Path,
        declared: Iterable[str],
        names: Iterable[str] = (),
        decision: Path | None = None,
    ) -> Iterator[Path]:
        keys = tuple(key for key in (TestName.of(item).key for item in names) if key)
        declared = tuple(declared)
        generated = _relative_folder(root, decision)
        with self._materialize(self._baseline, self._directory) as tree:
            test_only = keys and not production_changed(
                self._baseline, declared, generated
            )
            for path in declared:
                relative = DeclaredPath.parse(path).text
                source = root / relative
                if not source.is_file():
                    continue
                if test_only and holds_every_name(tree, relative, keys):
                    continue
                target = tree / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(source, target)
            yield tree
