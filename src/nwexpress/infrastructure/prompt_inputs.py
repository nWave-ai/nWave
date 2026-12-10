"""The reads the prompt verb makes before it renders: the template file, the examine level, the Jev consent and the request
text. Every file, environment and configuration-tier read lives here; the decisions are taken on the values returned.
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from nwcore.configuration.tiers import GLOBAL, REPOSITORY
from nwexpress.domain import examine_level
from nwexpress.domain.length_floors import LengthFloors
from nwexpress.domain.prompt_template import choose_template
from nwexpress.domain.refusal import Refusal
from nwexpress.domain.refusal_id import RefusalId
from nwexpress.infrastructure import declared_tiers
from nwexpress.infrastructure.package_paths import PackagePaths
from nwexpress.infrastructure.template_manifest_reader import read_template_manifest


if TYPE_CHECKING:
    from nwexpress.domain.jev_consent import JevConsent
    from nwexpress.infrastructure.workspace import Workspace


def template_file(arguments, workspace: Workspace, how) -> Path:
    """The shipped template the prompt renders; any other name is refused before anything is read or written."""
    manifest = read_template_manifest(PackagePaths.MANIFEST)
    name = arguments.template or manifest.prompt_for(
        LengthFloors.declared_version(workspace.schema_path.read_bytes())
    )
    listed = [
        template
        for template in manifest.in_use(PackagePaths.shipped_schema_versions())
        if (PackagePaths.TEMPLATES / f"{template}.tmpl").is_file()
    ]
    choice = choose_template(name, listed, manifest.is_retired(name))
    if choice.outcome == "usable":
        return PackagePaths.TEMPLATES / f"{name}.tmpl"
    command = how.command(
        "prompt",
        *how.run_args(),
        "--request",
        arguments.request,
        "--mode",
        arguments.mode or "auto",
        "--template",
        manifest.default,
    )
    if choice.outcome == "retired":
        raise Refusal(
            refusal_id=RefusalId.DANGLING_REFERENCE,
            what=f"the template {name} is no longer distributed",
            why=f"no shipped schema uses it: the shipped schemas are {PackagePaths.shipped_schemas()} and none names a template; {name} was removed from the checkout and git history keeps it; the shipped templates are {listed}",
            how=command,
        )
    raise Refusal(
        refusal_id=RefusalId.PART_INVALID,
        what=f"no template named {name!r}: the shipped templates are {listed}",
        why="the prompt renders one shipped template, and a name that is not one of them has no text to render",
        how=command,
    )


def examine_level_of(root: Path) -> examine_level.Resolved:
    """Resolved before anything is written, so a refused level leaves the workspace as it was."""
    examine = declared_tiers.catalog_examine()
    return examine_level.resolve(
        declared_tiers.examine_level_declared(root, Path.home(), REPOSITORY),
        declared_tiers.examine_level_declared(root, Path.home(), GLOBAL),
        examine,
    )


def consent_of(flag: str | None, root: Path) -> JevConsent:
    """Resolved before anything is written, so a refused consent leaves the workspace as it was."""
    from nwcore.configuration import ConfigurationLocations
    from nwcore.configuration.tier_files import tier_location
    from nwexpress.application import jev_protocol

    repository = tier_location(REPOSITORY, ConfigurationLocations.of(root))
    global_config = tier_location(
        GLOBAL, ConfigurationLocations.of(root, home=Path.home())
    )
    return jev_protocol.resolve(
        (
            jev_protocol.Declaration("--jev", () if flag is None else (flag,)),
            jev_protocol.Declaration(
                str(repository),
                declared_tiers.consent_declared(root, Path.home(), REPOSITORY),
            ),
            jev_protocol.Declaration(
                str(global_config),
                declared_tiers.consent_declared(root, Path.home(), GLOBAL),
            ),
        )
    )


def request_text(file: str, how) -> str:
    """The request file read as text; an unreadable one is refused with its WHAT, WHY and HOW."""
    try:
        return Path(file).read_text(encoding="utf-8")
    except (OSError, UnicodeDecodeError) as error:
        raise Refusal(
            refusal_id=RefusalId.INPUT_UNREADABLE,
            what=f"{file} cannot be read as text: {error}",
            why="the prompt carries the request verbatim, so the request file must be readable text",
            how=how.command(
                "prompt",
                *how.feature_args(),
                "--repo-root",
                "<clone>",
                "--request",
                "<request file>",
            ),
        ) from None
