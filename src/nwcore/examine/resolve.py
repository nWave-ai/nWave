from nwcore.domain.rigor.examine_limit import ExamineLimit


def resolved_examine_level(
    examine: ExamineLimit, repository: str | None, global_: str | None
) -> tuple[str, str]:
    """The level in effect with its source: project over global over the catalog default."""
    return examine.resolve(repository, global_)
