"""The projection of one declared step: its usage, the names it accepts, its admission declaration and its corrected
invocation, all read from one tuple of parameters.

Each answer is a function of the parameters alone, so the four cannot disagree about which names the step has. The head
lines and the field block are the two parts of the printed help that the parameters decide; a caller that prints its own
blocks around them (the command adapter's skill and sentence blocks) reads them here and adds nothing of the fields.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import TYPE_CHECKING

from nwcore.mode.api_form import ApiForm
from nwcore.params.accepted_of import accepted_of
from nwcore.params.declaration_of import declaration_of
from nwcore.params.field_line import field_line
from nwcore.params.invocation import invocation
from nwcore.params.usage_text import usage_text


if TYPE_CHECKING:
    from nwcore.admission import StepDeclaration, Submission
    from nwcore.domain.sizes.size import Size
    from nwcore.params.parameter import Parameter
    from nwcore.params.parameter_form import ParameterForm


@dataclass(frozen=True)
class StepParams:
    step_id: str
    title: str
    help: str
    size: Size | None
    parameters: tuple[Parameter, ...]
    api: ApiForm = field(default_factory=ApiForm)

    def __post_init__(self) -> None:
        """Own the parameters: a fresh tuple, so a caller's list is never aliased and the step is hashable and immutable by construction."""
        object.__setattr__(self, "parameters", tuple(self.parameters))

    @property
    def api_lines(self) -> tuple[str, ...]:
        """The declared keys of an api = 1 step, one labelled line each, in declaration order; a legacy step declares none and has no line."""
        form = self.api
        lines: list[str] = []
        if form.produces:
            lines.append(f"produces: {', '.join(form.produces)}")
        if form.completion is not None:
            lines.append(f"completion: {form.completion}")
        if form.stale is not None:
            lines.append(f"stale: {form.stale}")
        if form.template is not None:
            lines.append(f"template: {form.template}")
        if form.display is not None:
            lines.append(f"display: {form.display}")
        return tuple(lines)

    @property
    def head_lines(self) -> tuple[str, str]:
        return (f"step: {self.step_id} - {self.title}", f"help: {self.help}")

    @property
    def field_lines(self) -> tuple[str, ...]:
        return tuple(f"  - {field_line(p.field, p.tag)}" for p in self.parameters)

    @property
    def field_block(self) -> tuple[str, ...]:
        return ("fields:", *self.field_lines)

    @property
    def maps_sentences(self) -> bool:
        return any(parameter.field.covers_sentences for parameter in self.parameters)

    @property
    def usage(self) -> str:
        return usage_text(self.head_lines, self.field_block)

    @property
    def accepted(self) -> tuple[tuple[str, ParameterForm], ...]:
        return accepted_of(self.parameters)

    @property
    def declaration(self) -> StepDeclaration:
        return declaration_of(self.parameters)

    def how(self, submission: Submission) -> str:
        return invocation(self.step_id, self.parameters, submission)
