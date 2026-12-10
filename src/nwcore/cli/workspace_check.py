"""The check port of a workspace record: the values of the step, decided by nwcore's value owner against the mode's kinds. A file
value is a file when the path-facts port says so, so a wrapper's port decides it."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nwcore.cli.value_refusal import ValueRefusal
from nwcore.engine.checked import Checked
from nwcore.engine.rejected import Rejected
from nwcore.mode.parameter_values import check_values
from nwcore.ports.path_exists_port import PathKind
from nwcore.result.outcome import Built, Refused


if TYPE_CHECKING:
    from nwcore.mode.mode import Mode
    from nwcore.ports.path_exists_port import PathExistsPort


@dataclass(frozen=True)
class WorkspaceCheck:
    mode: Mode
    path_exists: PathExistsPort

    def run(self, step: Any, admitted: Any, journal: Any, log: Any) -> Any:
        checked = check_values(self.mode, step.id, admitted, self._is_file)
        if isinstance(checked, Refused):
            return Rejected(ValueRefusal(checked.refusal.first))
        return Built(Checked(values=checked.value))

    def _is_file(self, path: str) -> bool:
        return self.path_exists.kind(path) is PathKind.FILE
