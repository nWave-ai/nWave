"""The nwdes command words that an oracle approval defect names in its remedy."""

from nwcore.junit.approval_commands import ApprovalCommands


APPROVAL_COMMANDS = ApprovalCommands(
    observe="nwdes review observation add and close --subject oracle --slice",
    slice_set="nwdes slice set",
    junit_example="pytest: --junitxml=",
)
