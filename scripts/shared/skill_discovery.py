"""Discover skill entry points without treating their reference assets as skills."""

from pathlib import Path


#: Installed location of a skill body, the path a role READS when the skill is
#: not invocable through the Skill tool. Agent specs ship to ``~/.claude/agents/``
#: and address their siblings through the installed tree, never through a repo
#: path. One owner: docgen renders it and the invocability gate quotes it.
INSTALLED_SKILL_PATH = "~/.claude/skills/{skill}/SKILL.md"


def skill_entrypoints(skills_dir: Path) -> list[Path]:
    return (
        sorted(
            path
            for directory in skills_dir.iterdir()
            if directory.is_dir()
            for path in (
                [directory / "SKILL.md"]
                if (directory / "SKILL.md").is_file()
                else directory.glob("*.md")
            )
        )
        if skills_dir.is_dir()
        else []
    )
