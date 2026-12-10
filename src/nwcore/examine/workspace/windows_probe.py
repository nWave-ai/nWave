"""The outcome lines a probe prints when it starts a declared file by its path."""

from nwcore.examine.workspace.examine_wording import ExamineWording


def windows_probe_note(path, wording: ExamineWording):
    """The outcome line for a declared file the Windows probe starts, carrying the Windows guarantee."""
    return f"{wording.probe_prefix} {path} is started by path on Windows. {wording.windows_guarantee}\n"


def launched_by_path_note(path, error, wording: ExamineWording):
    """The outcome line for a declared file started by its path after the system refused its descriptor."""
    return (
        f"{wording.probe_prefix} {path} launched by path, because the system refused its descriptor "
        f"launch ({error.strerror or error}); the same file was verified again by device, inode, "
        "size and modification time.\n"
    )
