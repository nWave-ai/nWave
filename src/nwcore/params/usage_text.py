"""The usage text of a step: its head lines followed by its field block, with the newline the print adds.

The head lines and the field block come from StepParams, the one owner of both. The skill block and the request sentences
block of the legacy help are not part of the usage: they come from the workspace kit and the request file, which this
package never reads.
"""

from __future__ import annotations


def usage_text(head_lines: tuple[str, ...], field_block: tuple[str, ...]) -> str:
    return "\n".join((*head_lines, *field_block)) + "\n"
