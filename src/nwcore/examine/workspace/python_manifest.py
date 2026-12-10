"""The console commands a Python build manifest declares, read from its supplied bytes."""

import posixpath
import tomllib

from nwcore.examine.workspace.declaration import Declaration
from nwcore.examine.workspace.declared_command import DeclaredCommand
from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.examine.workspace.launch import Launch
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


def _unreadable_python(why, wording: ExamineWording):
    return Defect(
        f"InputUnreadable: {wording.python_manifest} at HEAD",
        why,
        "Commit a readable build manifest declaring the candidate console scripts.",
    )


def python_declaration(manifest, wording: ExamineWording):
    try:
        data = tomllib.loads(manifest.decode("utf-8"))
        scripts = data.get("project", {}).get("scripts", {})
        packages = (
            data.get("tool", {})
            .get("hatch", {})
            .get("build", {})
            .get("targets", {})
            .get("wheel", {})
            .get("packages", ())
        )
        parents = tuple(dict.fromkeys(posixpath.dirname(name) for name in packages))
    except (ValueError, UnicodeError, TypeError, AttributeError) as error:
        return checked(None, (_unreadable_python(str(error), wording),))
    if not isinstance(scripts, dict) or any(
        not isinstance(value, str) or ":" not in value for value in scripts.values()
    ):
        return checked(
            None,
            (
                _unreadable_python(
                    "Console scripts must declare MODULE:FUNCTION.", wording
                ),
            ),
        )
    return Built(
        Declaration(
            Launch.INTERPRETER,
            tuple(DeclaredCommand(name, target) for name, target in scripts.items()),
            parents or None,
        )
    )
