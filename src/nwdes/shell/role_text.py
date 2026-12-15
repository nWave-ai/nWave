"""argparse action for a role text flag: records the value and whether it came from a -file flag."""

import argparse


class RoleText(argparse.Action):
    def __call__(self, parser, namespace, value, option_string=None):
        item = (option_string.endswith("-file"), value)
        if self.const:
            setattr(
                namespace, self.dest, [*(getattr(namespace, self.dest) or []), item]
            )
        else:
            setattr(namespace, self.dest, item)
