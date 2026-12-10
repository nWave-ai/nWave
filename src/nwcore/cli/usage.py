"""The usage text of a tool: its program name, then the verbs and their arguments, as the second mode printed them, with the
stale verb added last."""

from __future__ import annotations

import shlex


USAGE_LINES = """  init --schema FILE --workspace DIR            create a workspace from a workflow file (default: the tool's own flow)
  help [STEP] --workspace DIR                   list the steps, or print one step and its parameters
  next --workspace DIR                          print the next step and its parameters
  record STEP --workspace DIR --NAME VALUE ...  record one step with its parameter values
  record STEP --help --workspace DIR            print one step and its parameters
  status --workspace DIR                        print every step with its revision count
  brief --workspace DIR                         print the document the mode declares
  prompt --workspace DIR --request FILE         print the prompt the next step names
  replay --workspace DIR                        re-record the stale steps from their kept submissions
  stale --workspace DIR                         print the recorded steps that no longer describe the work
"""


def usage_text(program: tuple[str, ...]) -> str:
    return f"usage: {shlex.join(program)} VERB ...\n{USAGE_LINES}"
