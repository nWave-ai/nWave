"""Pure decision core of the ``nwave-ai rigor`` command.

Functional core: total functions over immutable data. Every effect (files,
terminal, environment) stays in the shell (``nwave_ai.cli``). Errors are
returned values in ``nwave_ai.platform.result``.

Owned invariants (design record):
- INV1 resolution: project over global over the catalog default for every value.
- INV2 validation completes before any write plan is composed.
- INV3 the mutate function touches only rigor-owned keys.
- INV5 the review limits and the examine levels are read from the catalog; none is bound here.
"""

from __future__ import annotations

import textwrap
from dataclasses import dataclass
from typing import TYPE_CHECKING, Any

from nwave_ai.platform.result import Failure, Success


if TYPE_CHECKING:
    from nwcore.domain.rigor.examine_limit import ExamineLimit
    from nwcore.domain.rigor.limits import Limits
    from nwcore.domain.rigor.review_limit import ReviewLimit
    from nwcore.examine.examine_level import ExamineLevel


#: The Git sentence about the project file; the repository's .gitignore decides it.
PROJECT_FILE_GIT_LINE = (
    "The project file .nwave/config.json: this file may be tracked by Git, "
    "depending on your .gitignore."
)

#: What no examine level checks, stated once for every surface. A row not examined is never green.
NOT_COVERED_ANYWHERE = "security, load or checks on other machines"
NEVER_GREEN = "a row not examined is never green"

#: Width of every line the conversation prints, for screen readers.
TEXT_WIDTH = 78
QUESTION_COUNT = 6

GROUPS = ("producers", "reviewers", "executors")


@dataclass(frozen=True)
class ModelFact:
    """One provider/model pair aimed at a group or a published role."""

    target: str
    provider: str
    model: str


@dataclass(frozen=True)
class RigorAnswers:
    """Answers to the four questions, each Keep or an explicit value."""

    models: tuple[ModelFact, ...] | None  # None = unanswered; () = keep
    review_rounds: int | str | None  # None = unanswered; "current" = keep
    documents: str | None  # None = unanswered; "keep"|"yes"|"no"
    document_language: str | None
    hosts: str | None  # None = unanswered; "keep"|"none"|comma list
    confirmed: bool  # --yes or the interactive confirmation
    examine_level: str | None = None  # None = not answered; "current" = keep
    examine_sizes: tuple[str, ...] | None = (
        None  # None = not answered; the list the person gave
    )
    review_slice_sizes: tuple[str, ...] | None = (
        None  # None = not answered; the list the person gave
    )


@dataclass(frozen=True)
class Refusal:
    what: str
    why: str = ""
    how: str = ""

    def render(self) -> str:
        parts = [f"WHAT: {self.what}"]
        if self.why:
            parts.append(f"WHY: {self.why}")
        if self.how:
            parts.append(f"HOW: {self.how}")
        return "\n".join(
            line for part in parts for line in _wrapped(part, subsequent="      ")
        )


@dataclass(frozen=True)
class EffectiveScope:
    """The effective result with its sources, the one projection everyone reads."""

    roles: tuple[tuple[str, tuple[str, str]], ...]
    review_rounds: tuple[int, str]
    documents: tuple[dict[str, Any], str]
    examine_level: tuple[ExamineLevel, str]
    examine_sizes: tuple[tuple[str, ...], str]
    review_slice_sizes: tuple[tuple[str, ...], str]


@dataclass(frozen=True)
class HostResolution:
    """One host's outcome in the write plan."""

    name: str
    refusal: Refusal | None = None
    disclosure: str = ""  # printed before confirmation
    files: tuple[tuple[str, bytes], ...] = ()  # path (home-relative) -> new bytes
    backup: str | None = None  # path whose previous bytes move to path + ".nwave-bak"


def in_group(group: str, name: str, tools: str) -> bool:
    """Group membership: producers write, reviewers end in -reviewer, crafters end in -crafter.

    The groups overlap by name: a crafter that declares a write tool is both a
    producer and an executor, exactly as the request words them.
    """
    lowered = name.lower()
    if group == "reviewers":
        return lowered.endswith("-reviewer")
    if group == "executors":
        return lowered.endswith("-crafter")
    if group == "producers":
        declared = {part.strip().upper() for part in tools.split(",")}
        return "WRITE" in declared or "EDIT" in declared
    return False


def parse_model_set(
    token: str,
    published_roles: set[str] | frozenset[str] | dict[str, Any],
    groups: tuple[str, ...] = GROUPS,
) -> Success[ModelFact] | Failure[Refusal]:
    """Parse ``GROUP_OR_ROLE=PROVIDER/MODEL``; the pair is stored verbatim."""
    if "=" not in token:
        return Failure(
            Refusal(
                f"--model-set {token} is not target=provider/model.",
                "A model fact must name its target and one provider/model pair.",
                "Use --model-set producers=claude/opus-4-6 or "
                "--model-set nw-code-reviewer=codex/gpt-5.6.",
            )
        )
    target, _, pair = token.partition("=")
    if "/" not in pair:
        return Failure(
            Refusal(
                f"--model-set {token} carries no provider/model pair.",
                "The pair is stored verbatim; without a provider it cannot be read back.",
                "Write provider/model after the equals sign.",
            )
        )
    provider, _, model = pair.partition("/")
    if target in groups:
        return Success(ModelFact(target, provider, model))
    if target in published_roles:
        return Success(ModelFact(target, provider, model))
    return Failure(
        Refusal(
            f"The role name {target!r} is not published.",
            "Only published role names may receive a model fact.",
            "Publish the role under nWave/agents or pick a published role name "
            f"(published: {', '.join(sorted(published_roles))}).",
        )
    )


def _rounds_refusal(token: str, review: ReviewLimit) -> Refusal:
    return Refusal(
        f"{token!r} is not valid for review rounds. Valid answers are "
        f"{review.numbers_text()} and current.",
        f"A count is a limit; a number outside {review.range_text()} has no meaning.",
        f"Supply a whole number from {review.range_text()}, or current to keep the value in effect.",
    )


def parse_review_rounds(
    token: str, effective: int, review: ReviewLimit
) -> Success[int] | Failure[Refusal]:
    """A whole number in the catalog's review range, or ``current`` for the value in effect."""
    if token == "current":
        return Success(effective)
    try:
        value = int(token)
    except ValueError:
        return Failure(_rounds_refusal(token, review))
    if not review.accepts(value):
        return Failure(_rounds_refusal(token, review))
    return Success(value)


def parse_documents(token: str) -> Success[str] | Failure[Refusal]:
    if token in {"keep", "yes", "no"}:
        return Success(token)
    return Failure(
        Refusal(
            f"{token!r} is not valid for documents. Valid answers are keep, yes and no.",
            "The documents choice is a three-way answer.",
            "Supply yes, no or keep.",
        )
    )


def parse_hosts_answer(
    token: str, known: tuple[str, ...]
) -> Success[str] | Failure[Refusal]:
    """keep (or empty), none, or comma-separated declared host names."""
    text = token.strip()
    if text in {"", "keep"}:
        return Success("keep")
    if text == "none":
        return Success("none")
    names = [part.strip() for part in text.split(",") if part.strip()]
    unknown = [name for name in names if name not in known]
    if unknown:
        quoted = ", ".join(repr(name) for name in unknown)
        verb = "is not a known host" if len(unknown) == 1 else "are not known hosts"
        return Failure(
            Refusal(
                f"{quoted} {verb}. Known hosts: {', '.join(known)}.",
                "Only the hosts this installation declares can receive model choices.",
                "Answer again with known host names, or none.",
            )
        )
    return Success(text)


_EXAMPLE_ANSWER = {
    "--models": "keep",
    "--review-rounds": "current",
    "--examine-level": "current",
    "--documents": "keep",
    "--hosts": "none",
    "--document-language": "en",
}


def closed_terminal_refusal(remaining: tuple[str, ...]) -> Refusal:
    """The refusal when input ends: every question still without an answer, named."""
    count = len(remaining)
    noun = "question" if count == 1 else "questions"
    example = " ".join(f"{option} {_EXAMPLE_ANSWER[option]}" for option in remaining)
    return Refusal(
        f"no answer arrived for {count} {noun}: {', '.join(remaining)}. "
        "The terminal closed.",
        "A closed terminal cannot be asked, and a missing answer must not silently "
        "keep the old value.",
        "run the command again with one answer for each option, for example: "
        f"{example}. Or run the command on a terminal and answer the questions.",
    )


def not_covered_here(level: ExamineLevel) -> str:
    """What the level in effect leaves out: the repair rounds beyond its own, from its catalog row."""
    if level.repair_rounds == 0:
        return "any repair round"
    plural = "" if level.repair_rounds == 1 else "s"
    return f"more than {level.repair_rounds} repair round{plural}"


def summary_examine_lines(
    chosen: ExamineLevel | None, previous: tuple[ExamineLevel, str]
) -> tuple[str, ...]:
    """The examine level rows of the final summary: value, source, what it gives and misses.

    ``chosen`` None keeps the level in effect, and the rows say so.
    """
    previous_level, previous_source = previous
    changed = chosen is not None
    level = chosen if chosen is not None else previous_level
    if changed:
        head = f"  examine level: {level.name} (was {previous_level.name}, {previous_source})"
    else:
        head = f"  examine level: keep ({previous_level.name}, {previous_source})"
    return (
        *_wrapped(head, subsequent="    "),
        *_wrapped(f"gives: {level.describe()}", "    ", "      "),
        *_wrapped(
            f"not covered: {not_covered_here(level)}, {NOT_COVERED_ANYWHERE}",
            "    ",
            "      ",
        ),
        *_wrapped(NEVER_GREEN, "    ", "      "),
    )


def project_file_git_lines() -> tuple[str, ...]:
    """The Git sentence about the project file, wrapped at the printed width."""
    return tuple(_wrapped(PROJECT_FILE_GIT_LINE))


def _wrapped(text: str, initial: str = "", subsequent: str = "") -> list[str]:
    return textwrap.wrap(
        text,
        width=TEXT_WIDTH,
        initial_indent=initial,
        subsequent_indent=subsequent,
        break_on_hyphens=False,
        break_long_words=False,
    )


def _detail(text: str) -> list[str]:
    indent = "  " if text.startswith("  ") else ""
    continuation = indent + "  " if indent else ""
    return _wrapped(text.strip(), initial=indent, subsequent=continuation)


@dataclass(frozen=True)
class QuestionWords:
    """The words of one question: what it is, why change it, its answers, default and later."""

    what: str
    why: str
    answers: str
    default: str
    later: str
    details: tuple[str, ...] = ()


def question_block(number: int, name: str, words: QuestionWords) -> tuple[str, ...]:
    """One question: its title, the labelled paragraphs, and a blank line; the answer line follows."""
    lines = [f"Question {number} of {QUESTION_COUNT}: {name}", ""]
    lines += _wrapped(f"What it is: {words.what}")
    lines += _wrapped(f"Why change it: {words.why}")
    lines += _wrapped(f"Answers: {words.answers}")
    for detail in words.details:
        lines += _detail(detail)
    lines += _wrapped(f"Default: {words.default}")
    lines += _wrapped(f"Later: {words.later}")
    lines.append("")
    return tuple(lines)


def question(
    option: str, known_hosts: tuple[str, ...], current_language: str, limits: Limits
) -> tuple[tuple[str, ...], str]:
    """The block and the answer line of the question an option stands for."""
    if option == "--models":
        return (
            question_block(
                1,
                "model per role",
                QuestionWords(
                    what="the model one role uses for its work. A target is a role name, "
                    "or a group: producers, reviewers, executors.",
                    why="strong models for hard work, fast models for routine work.",
                    answers="keep changes nothing. target=provider/model sets one role or "
                    "group, for example producers=claude/opus-4-6. The value is stored as "
                    "written; nWave does not check it, so a wrong name shows only as a fail "
                    "when the role runs.",
                    default="keep, which leaves the models in effect.",
                    later="run nwave-ai rigor again to change it; --show lists each model "
                    "with its source.",
                ),
            ),
            "Answer (keep, or target=provider/model; Enter = keep): ",
        )
    if option == "--review-rounds":
        return (
            question_block(
                2,
                "review rounds",
                QuestionWords(
                    what="the maximum number of review passes over one piece of work. "
                    "Each round is one check by a reviewer who is not the author.",
                    why="few rounds can leave defects unseen; many rounds can find new "
                    "things and never stop.",
                    answers=f"a whole number from {limits.review.range_text()}, or current. Each round costs one "
                    "reviewer run. When a finding is still open at the limit, the work "
                    "stops and the finding goes to its owner. Reaching the limit is never "
                    "an approval.",
                    default=f"{limits.review.default}, the built-in default.",
                    later="--show prints the rounds with their source.",
                ),
            ),
            f"Answer ({limits.review.span_text()} or current; Enter = keep): ",
        )
    if option == "--examine-level":
        levels = tuple(
            f"  {level.name}: {level.describe()}." for level in limits.examine.levels
        )
        return (
            question_block(
                3,
                "examine level",
                QuestionWords(
                    what="EXAMINE: practical check by an examiner who has not seen the code.",
                    why="it finds what automatic tests miss.",
                    answers=f"{limits.examine.choices_text()}.",
                    details=(
                        *levels,
                        "A longer level is not safer. Repairs used up: NOT EXAMINED, "
                        "never a pass.",
                    ),
                    default=f"{limits.examine.default}: balances cost and risk.",
                    later="--show prints the level with its source.",
                ),
            ),
            f"Answer ({limits.examine.choices_text()}; Enter = keep): ",
        )
    if option == "--documents":
        return (
            question_block(
                4,
                "documents for people",
                QuestionWords(
                    what="a readable HTML page for people who do not read code, written "
                    "at the charter close. It uses plain language.",
                    why="share the result with the people who decide, or keep the output "
                    "for engineers only.",
                    answers="yes writes the page at each charter close and asks the "
                    "language next. Only yes asks the language, as question 5; no and "
                    "keep skip it. no writes no page. keep changes nothing.",
                    default="yes: a readable page per charter close; a broken diagram "
                    "refuses the run. Off: --documents no.",
                    later="--show prints the documents choice with its source.",
                ),
            ),
            "Answer (keep, yes or no; Enter = keep): ",
        )
    if option == "--document-language":
        return (
            question_block(
                5,
                "document language",
                QuestionWords(
                    what="the language the readable page is written in.",
                    why="write for the people who read the page, in their language.",
                    answers="a language code, for example en, de or it. The value is "
                    "stored as written.",
                    default=f"{current_language}, the language in effect.",
                    later="--show prints the language with the documents line.",
                ),
            ),
            "Answer (a language code; Enter = keep): ",
        )
    if option == "--hosts":
        return (
            question_block(
                6,
                "hosts",
                QuestionWords(
                    what="the tools on this machine that can also receive the model "
                    "choices.",
                    why="your tool reads its own files, not the project file.",
                    answers="host names separated by commas. The write changes files in "
                    "your home directory. A copy of each changed file is kept beside it, "
                    "with the ending .nwave-bak. codex and devin take no per-role model, "
                    "so they refuse. none and keep write no file.",
                    details=(f"Known hosts: {', '.join(known_hosts)}.",),
                    default="keep, which writes no host file; none does the same.",
                    later="rerun this command with a host list.",
                ),
            ),
            "Answer (host names, none or keep; Enter = keep): ",
        )
    raise ValueError(f"not a rigor question: {option!r}")


def opening_lines(state: tuple[str, ...]) -> tuple[str, ...]:
    """The opening text, printed once, then the values in effect with their sources."""
    return (
        "Quality scope for this project - nwave-ai rigor",
        "",
        *_wrapped(
            "You will answer 6 questions, one at a time. Each question says what it "
            "is, why change it and its default. Press Enter to keep the value in "
            "effect. A wrong answer asks the same question again. Question 5 is asked "
            "only when documents is yes. Nothing is written until you confirm at the "
            "end. The answers go to .nwave/config.json in this repository. The global "
            "file is read, never written."
        ),
        "",
        "What is in effect now:",
        *(f"  {line}" for line in state),
        "",
    )


def group_members(group: str, published: dict[str, str]) -> tuple[str, ...]:
    """Published role names in a group, from their name and declared tools."""
    return tuple(
        name
        for name, tools in sorted(published.items())
        if in_group(group, name, tools)
    )


def validate_answers(
    answers: RigorAnswers, published: dict[str, str]
) -> Success[RigorAnswers] | Failure[Refusal]:
    """INV2: every answer validates before any write plan exists.

    Returns Success of the validated answers or Failure carrying every missing
    question's option, so a script learns all of what it must supply.
    """
    missing: list[str] = []
    if answers.models is None:
        missing.append("--models")
    if answers.review_rounds is None:
        missing.append("--review-rounds")
    if answers.documents is None:
        missing.append("--documents")
    if answers.hosts is None:
        missing.append("--hosts")
    if missing:
        return Failure(
            Refusal(
                "Answers are missing for "
                + ", ".join(missing)
                + ", and no terminal is available to ask.",
                "A script cannot be asked questions; an unanswered question would "
                "silently keep the current value.",
                "Supply every option (" + ", ".join(missing) + ") or run the "
                "command on a terminal.",
            )
        )
    for fact in answers.models or ():
        parsed = parse_model_set(
            f"{fact.target}={fact.provider}/{fact.model}", set(published)
        )
        if isinstance(parsed, Failure):
            return Failure(parsed.error)
    if answers.documents in {"yes"} and not answers.document_language:
        if answers.confirmed:
            return Failure(
                Refusal(
                    "--documents yes requires --document-language.",
                    "The document language cannot be inferred without a terminal.",
                    "Supply --document-language, for example en or de.",
                )
            )
    return Success(answers)


def resolved_review_rounds(
    repo_tier: dict[str, Any], global_tier: dict[str, Any], review: ReviewLimit
) -> tuple[int, str]:
    """INV1: project over global over the catalog default, with its source."""
    review_section = repo_tier.get("review") if isinstance(repo_tier, dict) else None
    if isinstance(review_section, dict) and isinstance(
        review_section.get("max_rounds"), int
    ):
        return review_section["max_rounds"], "project"
    review_section = (
        global_tier.get("review") if isinstance(global_tier, dict) else None
    )
    if isinstance(review_section, dict) and isinstance(
        review_section.get("max_rounds"), int
    ):
        return review_section["max_rounds"], "global"
    return review.default, "built-in default"


def resolved_documents(
    repo_tier: dict[str, Any], global_tier: dict[str, Any]
) -> tuple[dict[str, Any], str]:
    """The readable-brief choice with its source; absent means enabled in English."""
    for tier, source in ((repo_tier, "project"), (global_tier, "global")):
        documents = tier.get("documents") if isinstance(tier, dict) else None
        if isinstance(documents, dict):
            brief = documents.get("readable_brief")
            if isinstance(brief, dict) and isinstance(brief.get("enabled"), bool):
                return brief, source
    return {"enabled": True, "language": "en"}, "built-in default"


def resolved_role_model(
    role: str,
    repo_tier: dict[str, Any],
    global_tier: dict[str, Any],
    declared: str,
) -> tuple[str, str]:
    """The role model with its source; ``declared`` is the spec's own model."""
    for tier, source in ((repo_tier, "project"), (global_tier, "global")):
        runtime = tier.get("model_runtime") if isinstance(tier, dict) else None
        if isinstance(runtime, dict):
            roles = runtime.get("roles")
            if isinstance(roles, dict):
                pair = roles.get(role)
                if isinstance(pair, dict):
                    return (
                        f"{pair.get('provider')}/{pair.get('model')}",
                        source,
                    )
    if declared:
        return declared, "built-in default"
    return "none declared in project or global", "built-in default"


def _declared_level(
    tier: dict[str, Any], source: str, examine: ExamineLimit
) -> Success[str | None] | Failure[Refusal]:
    """The level one tier declares, None when it declares none; a declared non-level refuses."""
    examine_section = tier.get("examine") if isinstance(tier, dict) else None
    if examine_section is None:
        return Success(None)
    if not isinstance(examine_section, dict):
        return Failure(_examine_refusal(source, examine_section, examine))
    if "level" not in examine_section:
        return Success(None)
    level = examine_section["level"]
    if isinstance(level, str) and examine.named(level) is not None:
        return Success(level)
    return Failure(_examine_refusal(source, level, examine))


def parse_examine_level(
    token: str, examine: ExamineLimit
) -> Success[str] | Failure[Refusal]:
    """A level name the catalog holds, or current for the level in effect; every other text is refused."""
    if token == "current" or examine.named(token) is not None:
        return Success(token)
    return Failure(
        Refusal(
            f"examine level {token!r} is not valid. Valid values are "
            f"{examine.and_current_text()}.",
            f"Only {examine.count_word()} levels exist; each fixes how many examinations a delivery admits.",
            f"Supply {examine.or_text()}, or current to keep the level in effect.",
        )
    )


def _examine_refusal(source: str, value: object, examine: ExamineLimit) -> Refusal:
    return Refusal(
        f"examine.level in the {source} file is {value!r}, which is not a level name.",
        f"Only {examine.and_text()} are levels; each fixes how many examinations a delivery admits.",
        f"Set examine.level to {examine.or_text()} in that file, or remove it.",
    )


def resolved_examine_level(
    repo_tier: dict[str, Any], global_tier: dict[str, Any], examine: ExamineLimit
) -> Success[tuple[ExamineLevel, str]] | Failure[Refusal]:
    """INV1, INV2: project over global over the catalog default; a non-level refuses.

    A tier that declares a valid level decides before the next tier is read, so a
    project level is never checked against the global file, as before.
    """
    repository = _declared_level(repo_tier, "project", examine)
    if isinstance(repository, Failure):
        return repository
    if repository.unwrap() is not None:
        name, source = examine.resolve(repository.unwrap(), None)
    else:
        global_level = _declared_level(global_tier, "global", examine)
        if isinstance(global_level, Failure):
            return global_level
        name, source = examine.resolve(None, global_level.unwrap())
    level = examine.named(name)
    if level is None:
        raise ValueError(f"resolved examine level is not in the catalog: {name!r}")
    return Success((level, source))


def show_lines(effective: EffectiveScope) -> list[str]:
    """The ``--show`` projection: per role model, review limit, examine level, documents."""
    lines: list[str] = []
    if not effective.roles:
        lines.append("(no published roles found)")
    for role, (pair, source) in effective.roles:
        lines.append(f"role {role}: {pair} ({source})")
    rounds, source = effective.review_rounds
    lines.append(f"review rounds: {rounds} ({source})")
    level, source = effective.examine_level
    lines.append(f"examine level: {level.name} ({source})")
    lines += _wrapped(f"gives: {level.describe()}", "  ", "    ")
    lines += _wrapped(
        f"not covered at this level: {not_covered_here(level)}", "  ", "    "
    )
    lines.append(f"  not covered at any level: {NOT_COVERED_ANYWHERE}")
    lines.append(f"  {NEVER_GREEN}")
    sizes, source = effective.examine_sizes
    lines.append(f"examine sizes: {', '.join(sizes)} ({source})")
    sizes, source = effective.review_slice_sizes
    lines.append(f"review slice sizes: {', '.join(sizes)} ({source})")
    brief, source = effective.documents
    if brief.get("enabled"):
        lines.append(f"documents: yes, language {brief.get('language')} ({source})")
    else:
        lines.append(f"documents: no ({source})")
    return lines


def _with_owned(section: Any, owned: dict[str, Any]) -> dict[str, Any]:
    """Pure: the section with the rigor-owned keys set; every sibling key survives."""
    merged = dict(section) if isinstance(section, dict) else {}
    merged.update(owned)
    return merged


def rigor_mutate(document: dict[str, Any], plan: dict[str, Any]) -> None:
    """INV3: set only the rigor-owned keys at each depth; every other key survives.

    ``plan`` carries the validated answers; keeps write nothing for their area.
    """
    if plan["review_rounds"] is not None:
        document["review"] = _with_owned(
            document.get("review"), {"max_rounds": plan["review_rounds"]}
        )
    if plan["review_slice_sizes"] is not None:
        document["review"] = _with_owned(
            document.get("review"), {"slice_sizes": list(plan["review_slice_sizes"])}
        )
    if plan["examine_sizes"] is not None:
        document["examine"] = _with_owned(
            document.get("examine"), {"sizes": list(plan["examine_sizes"])}
        )
    if plan["examine_level"] is not None:
        document["examine"] = _with_owned(
            document.get("examine"), {"level": plan["examine_level"]}
        )
    if plan["documents_enabled"] is not None:
        documents = document.get("documents")
        brief = documents.get("readable_brief") if isinstance(documents, dict) else None
        document["documents"] = _with_owned(
            documents,
            {
                "readable_brief": _with_owned(
                    brief,
                    {
                        "enabled": plan["documents_enabled"],
                        "language": plan["documents_language"],
                    },
                )
            },
        )
    if plan["role_pairs"]:
        runtime = document.get("model_runtime")
        runtime = dict(runtime) if isinstance(runtime, dict) else {}
        roles = runtime.get("roles")
        roles = dict(roles) if isinstance(roles, dict) else {}
        for role, pair in plan["role_pairs"].items():
            roles[role] = _with_owned(
                roles.get(role), {"provider": pair[0], "model": pair[1]}
            )
        runtime["roles"] = roles
        document["model_runtime"] = runtime


def write_plan(answers: RigorAnswers, published: dict[str, str]) -> dict[str, Any]:
    """The pure project-side plan: which keys change, which roles get pairs."""
    role_pairs: dict[str, tuple[str, str]] = {}
    role_facts: list[ModelFact] = []
    for fact in answers.models or ():
        if fact.target in GROUPS:
            for role in group_members(fact.target, published):
                role_pairs[role] = (fact.provider, fact.model)
                role_facts.append(ModelFact(role, fact.provider, fact.model))
        else:
            role_pairs[fact.target] = (fact.provider, fact.model)
            role_facts.append(fact)
    documents_enabled = None
    documents_language = None
    if answers.documents == "yes":
        documents_enabled = True
        documents_language = answers.document_language or "en"
    elif answers.documents == "no":
        documents_enabled = False
        documents_language = answers.document_language or "en"
    review_rounds = (
        answers.review_rounds if answers.review_rounds != "current" else None
    )
    examine_level = (
        answers.examine_level
        if answers.examine_level not in (None, "current")
        else None
    )
    return {
        "review_rounds": review_rounds,
        "examine_level": examine_level,
        "examine_sizes": answers.examine_sizes,
        "review_slice_sizes": answers.review_slice_sizes,
        "documents_enabled": documents_enabled,
        "documents_language": documents_language,
        "role_pairs": role_pairs,
        "role_facts": tuple(role_facts),
    }


@dataclass(frozen=True)
class Options:
    """The parsed command line: which question carries which option value."""

    show: bool
    yes: bool
    model_sets: tuple[str, ...] | None
    review_rounds: str | None
    documents: str | None
    document_language: str | None
    hosts: str | None
    examine_level: str | None
    examine_sizes: str | None
    review_slice_sizes: str | None


def parse_options(argv: tuple[str, ...]) -> Success[Options] | Failure[Refusal]:
    """The pure command-line grammar; the shell renders its refusals."""
    show = False
    yes = False
    model_sets: tuple[str, ...] | None = None
    review_rounds: str | None = None
    documents: str | None = None
    document_language: str | None = None
    hosts: str | None = None
    examine_level: str | None = None
    examine_sizes: str | None = None
    review_slice_sizes: str | None = None
    index = 0
    while index < len(argv):
        option = argv[index]
        if option == "--show":
            show = True
            index += 1
            continue
        if option == "--yes":
            yes = True
            index += 1
            continue
        if option in {
            "--model-set",
            "--review-rounds",
            "--documents",
            "--document-language",
            "--hosts",
            "--examine-level",
            "--examine-sizes",
            "--review-slice-sizes",
            "--models",
        }:
            if index + 1 >= len(argv):
                return Failure(
                    Refusal(
                        f"{option} needs a value.",
                        "Every option carries exactly one value.",
                        "Supply the value after the option.",
                    )
                )
            value = argv[index + 1]
            if option == "--model-set":
                values = [value]
                index += 1
                while index + 1 < len(argv) and not argv[index + 1].startswith("--"):
                    index += 1
                    values.append(argv[index])
                model_sets = (*(model_sets or ()), *values)
                index += 1
                continue
            elif option == "--examine-level" and examine_level is None:
                examine_level = value
            elif option == "--examine-sizes" and examine_sizes is None:
                examine_sizes = value
            elif option == "--review-slice-sizes" and review_slice_sizes is None:
                review_slice_sizes = value
            elif option == "--review-rounds" and review_rounds is None:
                review_rounds = value
            elif option == "--documents" and documents is None:
                documents = value
            elif option == "--document-language" and document_language is None:
                document_language = value
            elif option == "--hosts" and hosts is None:
                hosts = value
            elif option == "--models" and value == "keep" and model_sets is None:
                model_sets = ()
            else:
                return Failure(
                    Refusal(
                        f"{option} is given twice or contradicts another option.",
                        "Each question takes one answer.",
                        "Give the option once.",
                    )
                )
            index += 2
            continue
        return Failure(
            Refusal(
                f"Unknown option {option}.",
                "The rigor command does not know it.",
                "Check the usage line and correct the option.",
            )
        )
    return Success(
        Options(
            show=show,
            yes=yes,
            model_sets=model_sets,
            review_rounds=review_rounds,
            documents=documents,
            document_language=document_language,
            hosts=hosts,
            examine_level=examine_level,
            examine_sizes=examine_sizes,
            review_slice_sizes=review_slice_sizes,
        )
    )


SIZE_OPTION_HOW = (
    "run the command again with {option} listing S, M, L, each once, for example {option} M,L; "
    "leave the option out to keep the value in effect"
)
SIZE_KEY_WHY = (
    "{key} decides which steps of a delivery are examined or reviewed per slice; "
    "a list the rule cannot read would decide nothing"
)


def parse_size_option(
    token: str, option: str, key: str
) -> Success[tuple[str, ...]] | Failure[Refusal]:
    """The sizes a size option names, in the order written. The nwcore size check decides them; this shell only splits the token."""
    from nwcore.domain.configuration.checks.sizes import size_list
    from nwcore.result.outcome import Refused as CoreRefused

    outcome = size_list(tuple(token.split(",")))
    if isinstance(outcome, CoreRefused):
        defect = outcome.defects[0]
        return Failure(
            Refusal(
                f"{option} names no valid size list: {defect.why}",
                SIZE_KEY_WHY.format(key=key),
                SIZE_OPTION_HOW.format(option=option),
            )
        )
    return Success(outcome.value)


def resolved_size_list(
    repo_tier: dict[str, Any],
    section: str,
    name: str,
    default: tuple[str, ...],
) -> Success[tuple[tuple[str, ...], str]] | Failure[Refusal]:
    """The list the project declares under section.name, or the built-in default: a declared list the check refuses is refused."""
    from nwcore.domain.configuration.checks.sizes import size_list
    from nwcore.result.outcome import Refused as CoreRefused

    owner = repo_tier.get(section)
    declared = owner.get(name) if isinstance(owner, dict) else None
    if declared is None:
        return Success((default, "built-in default"))
    outcome = size_list(declared)
    if isinstance(outcome, CoreRefused):
        defect = outcome.defects[0]
        return Failure(
            Refusal(
                f"{section}.{name} in the project file is {declared!r}, which is not a valid size list: {defect.why}",
                SIZE_KEY_WHY.format(key=f"{section}.{name}"),
                f"set {section}.{name} in .nwave/config.json to a list of S, M, L, each once, or remove it to use the built-in default",
            )
        )
    return Success((outcome.value, "project"))


def built_in_size_pairs() -> tuple[
    tuple[tuple[str, ...], str], tuple[tuple[str, ...], str]
]:
    """The two size lists as the catalog holds them, each with the source built-in default."""
    from nwcore.domain.configuration.common_keys import (
        EXAMINE_SIZES_DEFAULT,
        REVIEW_SLICE_SIZES_DEFAULT,
    )

    return (
        (EXAMINE_SIZES_DEFAULT, "built-in default"),
        (REVIEW_SLICE_SIZES_DEFAULT, "built-in default"),
    )


def resolved_size_lists(
    repo_tier: dict[str, Any],
) -> (
    Success[tuple[tuple[tuple[str, ...], str], tuple[tuple[str, ...], str]]]
    | Failure[Refusal]
):
    """The two size lists the project declares, each with its source; a declared list the check refuses is refused."""
    from nwcore.domain.configuration.common_keys import (
        EXAMINE_SIZES_DEFAULT,
        REVIEW_SLICE_SIZES_DEFAULT,
    )

    examine = resolved_size_list(repo_tier, "examine", "sizes", EXAMINE_SIZES_DEFAULT)
    if isinstance(examine, Failure):
        return examine
    slices = resolved_size_list(
        repo_tier, "review", "slice_sizes", REVIEW_SLICE_SIZES_DEFAULT
    )
    if isinstance(slices, Failure):
        return slices
    return Success((examine.unwrap(), slices.unwrap()))
