"""The refusals of a public set the examiner cannot read: an examine.public that HEAD does not commit, and no public file at all."""

from nwcore.examine.workspace.examine_wording import ExamineWording
from nwcore.result.defect import Defect


def uncommitted_public_declaration(committed, working, wording: ExamineWording):
    """The refusal of a working tree that declares the public paths where HEAD does not, or None.

    ``committed`` and ``working`` are the paths each side declares, empty when it declares none. The examiner reads
    the committed files only, so a declaration that is not committed would be ignored without a word.
    """
    if committed or not working:
        return None
    key, file = wording.public_key, wording.configuration_file
    return Defect(
        f"InputUnreadable: {key} in {file} is not committed",
        f"the working tree declares {key} in {file} and HEAD does not, and {wording.actor} reads the committed "
        f"files only, so the declaration would be ignored and {wording.actor} would read other documents than "
        "the project declared",
        f"Commit it with: git add {file} && git commit -m 'Declare {key}', then rebuild {wording.prompt}.",
    )


def empty_public_set(wording: ExamineWording):
    """The refusal of a candidate whose public projection holds no file: the examiner would read nothing."""
    folders = ", ".join(wording.default_public_folders)
    example = f"{wording.default_public_folders[0]}/README.md"
    return Defect(
        f"InputUnreadable: no public file at HEAD for {wording.actor}",
        f"no committed file lies under the default public folders ({folders}) or matches a path declared in "
        f"{wording.public_key} in {wording.configuration_file}, so {wording.actor} would read nothing",
        f"Commit at least one public file: add a Markdown file under one of those folders, for example {example}, "
        f"and commit it; or declare the files {wording.actor} may read in {wording.configuration_file}, for "
        f"example {wording.public_declaration_example}, commit that file, then rebuild {wording.prompt}.",
    )
