"""Who runs the judges of a record: an explicit choice that every caller states, with no default.

RunDeclaredJudges (run_declared_judges): the engine runs the judges the flow declares for the step, after the caller's check and
before the append. CheckOwnsJudges (check_owns_judges): the caller's check runs them itself.

RecordPorts takes one of the two as a required field, so a record cannot be built without stating which of them runs the
judges. This module names the choice; each type is declared in its own module.
"""

from __future__ import annotations

from nwcore.engine.check_owns_judges import CheckOwnsJudges
from nwcore.engine.run_declared_judges import RunDeclaredJudges


JudgeOwnership = RunDeclaredJudges | CheckOwnsJudges

__all__ = ["CheckOwnsJudges", "JudgeOwnership", "RunDeclaredJudges"]
