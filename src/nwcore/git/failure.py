"""The sentence that says why a git run did not succeed, in the wording both tools already print."""

from nwcore.git.git_run import GitRun, GitTimedOut, GitUnstarted


def _message(output: bytes | str) -> str:
    if isinstance(output, bytes):
        return output.decode("utf-8", "replace").rstrip()
    return output.rstrip()


def failure_text(result: GitRun) -> str:
    if isinstance(result, GitTimedOut):
        return f"git did not finish within {result.seconds} seconds."
    if isinstance(result, GitUnstarted):
        return f"git could not start: {result.reason}."
    message = _message(result.stderr)
    if message:
        return f"git exited {result.code}: {message}"
    return f"git exited {result.code} with no message."
