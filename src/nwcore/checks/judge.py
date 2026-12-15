"""A judge: a pure function from the facts of a record to the findings it reports. It performs no effect."""

from collections.abc import Callable

from nwcore.checks.facts import Facts
from nwcore.checks.finding import Finding


Judge = Callable[[Facts], tuple[Finding, ...]]
