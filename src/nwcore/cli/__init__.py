"""The generic entry point of nwcore: a flow file and a judges module become the nine verbs, a command line and the exit
codes and refusals printed from parts.

The entry point is the composition root of a tool. It imports the default adapters (nwcore.adapters) through
nwcore.cli.default_effect_ports; no kind module and no engine module imports this package or the adapters. Each verb is a
function of a VerbContext that returns an ExitReport: the decisions are the engine's, the reads and writes of the workspace
are the shell's, and the effects reach the shell only through the EffectPorts value the caller passes.
"""
