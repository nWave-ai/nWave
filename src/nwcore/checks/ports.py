"""The closed names of the effects a probe may use. The names are declared here; no effect is implemented here."""

from enum import StrEnum


class Ports(StrEnum):
    GIT = "git"
    RUN_COMMAND = "run_command"
    READ_FILE = "read_file"
    PATH_EXISTS = "path_exists"
    PARSE_JUNIT = "parse_junit"
    WORKSPACE_WRITE = "workspace_write"
    CLOCK = "clock"
