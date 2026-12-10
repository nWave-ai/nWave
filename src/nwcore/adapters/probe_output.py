"""The effect that writes a probe's output: the child's streams, with the candidate path masked, to this process's streams."""

import sys

from nwcore.examine.workspace.masking import mask_candidate


def pass_through_output(result, candidate):
    """Write the child's streams with the candidate path masked, and return its exit status."""
    sys.stdout.buffer.write(mask_candidate(result.stdout, candidate))
    sys.stderr.buffer.write(mask_candidate(result.stderr, candidate))
    return result.returncode
