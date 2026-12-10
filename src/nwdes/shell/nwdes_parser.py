"""The nwdes argument parser: refuses a role verb's argument problems through the shared refusal."""

from nwcore.cli.refusing_parser import RefusingParser
from nwcore.cli.usage_error import UsageError
from nwdes import drafts


class NwdesParser(RefusingParser):
    def __init__(self, *args, **kwargs):
        kwargs.setdefault("allow_abbrev", False)
        super().__init__(*args, **kwargs)

    def parse_args(self, args=None, namespace=None):
        result = super().parse_args(args, namespace)
        if getattr(result, "verb", None) == "review" and hasattr(result, "role_verb"):
            result.review_scope = drafts.review_scope(
                result.subject, result.slice, replay=result.review_replay
            )
        if getattr(result, "verb", None) in drafts.KINDS and hasattr(
            result, "role_verb"
        ):
            problems = drafts.argument_problems(
                result.verb, result.role_verb, vars(result)
            )
            if problems:
                if result.verb == "review" or any(
                    field.role_refused
                    for verb in drafts.role_verbs(result.verb)
                    if verb.name == result.role_verb
                    for field in verb.fields
                ):
                    raise UsageError(defects=tuple(problems))
                self.error(
                    "; ".join(
                        problem.what + ": " + problem.why + " HOW: " + problem.how
                        for problem in problems
                    )
                )
        return result
