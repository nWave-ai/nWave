"""The receipt of the skills a plugin put in a host: which files were written, and their sha256 at the time.

The removal deletes only what the receipt names and only while a file still has the sha256 the receipt holds, so a file the user
edited, or wrote beside the plugin's own, is never taken away. A path in the receipt is relative to the skills folder of the host
and has exactly two segments, SKILL-FOLDER/FILE, each a plain name: a receipt that names a path outside that shape is refused when
it is read, so a hand-edited receipt cannot point the removal at another file.
"""

from __future__ import annotations

import json
from dataclasses import dataclass

from nwexpress.domain.plugin_check.plugin_file_name import file_name_defect
from nwexpress.domain.plugin_source.sha256_text import is_sha256_hex


RECEIPT_VERSION = 1


@dataclass(frozen=True)
class SkillReceipt:
    plugin: str
    version: str
    tree_digest: str
    files: tuple[tuple[str, str], ...]

    def __post_init__(self) -> None:
        for path, _ in self.files:
            if not _is_skill_path(path):
                raise ValueError(f"not a path inside the skills folder: {path!r}")

    def skill_folders(self) -> tuple[str, ...]:
        return tuple(sorted({path.split("/")[0] for path, _ in self.files}))

    def to_bytes(self) -> bytes:
        document = {
            "receipt_version": RECEIPT_VERSION,
            "plugin": self.plugin,
            "version": self.version,
            "tree_digest": self.tree_digest,
            "files": {path: digest for path, digest in self.files},
        }
        return (json.dumps(document, indent=2, sort_keys=True) + "\n").encode("utf-8")

    @staticmethod
    def parse(content: bytes) -> SkillReceipt | None:
        """The receipt a file holds, or None when it is not a receipt of this format."""
        try:
            document = json.loads(content.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            return None
        if not isinstance(document, dict) or document.get("receipt_version") != 1:
            return None
        plugin = document.get("plugin")
        version = document.get("version")
        digest = document.get("tree_digest")
        listed = document.get("files")
        if not (
            isinstance(plugin, str)
            and isinstance(version, str)
            and isinstance(digest, str)
            and isinstance(listed, dict)
        ):
            return None
        files = []
        for path, sha in sorted(listed.items()):
            if (
                not _is_skill_path(path)
                or not isinstance(sha, str)
                or not is_sha256_hex(sha)
            ):
                return None
            files.append((path, sha))
        return SkillReceipt(plugin, version, digest, tuple(files))


def _is_skill_path(path: object) -> bool:
    if not isinstance(path, str):
        return False
    parts = path.split("/")
    return len(parts) == 2 and all(file_name_defect(part) is None for part in parts)
