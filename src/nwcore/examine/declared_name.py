"""The shape of a declared name: a command or suite name is one word of letters, digits, '-' and '_' that starts with a letter
or a digit. The one definition, read by the declaration of commands and by the declaration of suites."""

import re


DECLARED_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]*")
