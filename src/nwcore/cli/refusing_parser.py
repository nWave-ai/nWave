"""An argparse parser whose usage error is raised as a refusal, not as argparse's bare exit.

A tool gives its own refusal by overriding refusal: the error it raises is what the tool's dispatch catches and prints.
Sub-parsers are made from the same class, so they refuse the same way.
"""

from __future__ import annotations

import argparse
from typing import NoReturn

from nwcore.cli.usage_error import UsageError


class RefusingParser(argparse.ArgumentParser):
    def error(self, message: str) -> NoReturn:
        raise self.refusal(message)

    def refusal(self, message: str) -> Exception:
        """The exception a usage error raises; a tool subclass returns its own refusal type."""
        return UsageError(message)
