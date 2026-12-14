"""The plan of one probe: the argv it runs, the scratch it runs in, and the environment it is given."""

import json
import posixpath

from nwcore.examine.workspace.command_environment import command_environment
from nwcore.examine.workspace.launch import Launch
from nwcore.examine.workspace.layout import SCRATCH_DIRECTORY
from nwcore.examine.workspace.probe_plan import ProbePlan
from nwcore.examine.workspace.probe_request import ProbeRequest
from nwcore.examine.workspace.probe_runtime import ProbeRuntime
from nwcore.examine.workspace.workspace_rules import WorkspaceRules
from nwcore.paths.containment import contained
from nwcore.result.checks import checked
from nwcore.result.defect import Defect
from nwcore.result.outcome import Built


_PROBE_LAUNCHER = (
    "import sys,importlib;"
    "roots,entry,args=__import__('json').loads(sys.argv[1]);"
    "sys.path[:0]=roots;sys.argv=args;"
    "module,function=entry.split(':',1);"
    "target=importlib.import_module(module);"
    "target=__import__('functools').reduce(getattr,function.split('.'),target);"
    "sys.exit(target())"
)


def _probe_argv(executable, import_roots, entry, argv):
    return (
        executable,
        "-I",
        "-B",
        "-c",
        _PROBE_LAUNCHER,
        json.dumps((import_roots, entry, argv)),
    )


def _import_roots(projection, runtime: ProbeRuntime):
    if projection.package_parents:
        return tuple(
            posixpath.join(runtime.candidate, parent)
            for parent in projection.package_parents
        )
    return (
        *((runtime.candidate + "/src",) if runtime.has_source_directory else ()),
        runtime.candidate,
    )


def _program(projection, target, argv, runtime: ProbeRuntime):
    """The argv to run and the declared file to run it from, when the launch is a declared file."""
    if projection.launch is Launch.DECLARED_EXECUTABLE:
        return tuple(argv), target
    return (
        _probe_argv(
            runtime.executable,
            _import_roots(projection, runtime),
            target,
            argv,
        ),
        None,
    )


def prepare_probe(
    projection,
    workspace,
    request: ProbeRequest,
    runtime: ProbeRuntime,
    rules: WorkspaceRules,
):
    argv = request.argv
    bad = tuple(
        arg
        for arg, resolved in zip(argv[1:], request.resolved_arguments, strict=True)
        if posixpath.isabs(arg)
        or posixpath.isabs(
            arg.split("=", 1)[1] if arg.startswith("--") and "=" in arg else arg
        )
        or not contained(resolved, workspace.path, rules.flavour)
    )
    commands = {command.name: command.target for command in projection.commands}
    if not argv or argv[0] not in commands or bad:
        return checked(
            None,
            (
                Defect(
                    f"{rules.wording.probe_refusal}: "
                    + (" ".join(argv) or "empty command"),
                    f"{rules.wording.probe_admission} Admitted commands: "
                    + ", ".join(commands),
                    rules.wording.probe_refused_how,
                ),
            ),
        )
    scratch = workspace.path + "/" + SCRATCH_DIRECTORY
    program, executable = _program(projection, commands[argv[0]], argv, runtime)
    return Built(
        ProbePlan(
            program,
            scratch,
            command_environment(
                runtime.environment.get("PATH"),
                runtime.environment.get("LANG"),
                scratch,
            ),
            runtime.candidate,
            executable,
            projection.build,
            argv[0],
            next(
                command.timeout
                for command in projection.commands
                if command.name == argv[0]
            ),
        )
    )
