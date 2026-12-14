"""The checks of the documents keys: the readable brief object, the flag that keeps the HTML pages, the documents root, the container folder of a kind and the protected folders."""

from nwcore.domain.configuration.checks.directories import (
    NOT_REPOSITORY_RELATIVE,
    NOT_TEXT,
    directory_reason,
)
from nwcore.result.checks import refuse
from nwcore.result.outcome import Built


DEFAULT_HOW = ""


def readable_brief(value: object, _limit: object = None):
    if (
        not isinstance(value, dict)
        or set(value) - {"enabled", "language"}
        or not isinstance(value.get("enabled"), bool)
        or not isinstance(value.get("language"), str)
    ):
        return refuse(
            "ConfigurationMalformed",
            "Expected an object with a boolean enabled and a string language.",
            DEFAULT_HOW,
        )
    return Built(value)


def html_flag(value: object, _limit: object = None):
    if not isinstance(value, bool):
        return refuse(
            "ConfigurationMalformed",
            "Expected true or false.",
            "Set {key} to true or false in {source}, or remove it to keep the pages.",
        )
    return Built(value)


def document_root(value: object, _limit: object = None):
    """The folder every document kind is placed under: a repository-relative folder, never an absolute or escaping one."""
    reason = directory_reason(value)
    if reason == NOT_TEXT:
        return refuse(
            "ConfigurationMalformed",
            "Expected a folder name string for the documents root.",
            "Set {key} to a repository-relative folder such as docs/nwave in {source}, or remove it to use docs.",
        )
    if reason == NOT_REPOSITORY_RELATIVE:
        return refuse(
            "DestinationInvalid",
            "The documents root must stay inside the repository: no absolute path, no .. segment, no line break.",
            "Set {key} in {source} to a repository-relative folder such as docs/nwave, with no .. segment.",
        )
    return Built(value)


def container_folder(value: object, _limit: object = None):
    """The container folder of one kind: a folder name placed under the documents root, never an escaping one."""
    reason = directory_reason(value)
    if reason == NOT_TEXT:
        return refuse(
            "ConfigurationMalformed",
            "Expected a folder name string for the container of the document kind.",
            "Set {key} to a folder name such as studies in {source}, or remove it to keep the kind folder.",
        )
    if reason == NOT_REPOSITORY_RELATIVE:
        return refuse(
            "DestinationInvalid",
            "The container must stay inside the documents root: no absolute path, no .. segment, no line break.",
            "Set {key} in {source} to a folder name such as studies, with no .. segment.",
        )
    return Built(value)


def protected_folders(value: object, _limit: object = None):
    """The protected folders: a non-empty list (or the default tuple) of repository-relative folder strings."""
    if not isinstance(value, (list, tuple)) or not value:
        return refuse(
            "ConfigurationMalformed",
            "Expected a non-empty list of folder name strings for the protected folders.",
            'Set {key} to a non-empty list of repository-relative folders such as ["docs/guides"] in {source}, or remove it to use the default folders.',
        )
    for folder in value:
        if not isinstance(folder, str) or not folder or directory_reason(folder):
            return refuse(
                "DestinationInvalid",
                "Every item of the protected folders list must be a repository-relative folder string: no absolute path, no .. segment, no line break.",
                "Set {key} in {source} to a list of repository-relative folder strings with no .. segment.",
            )
    return Built(value)
