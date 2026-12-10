"""A branch name that git accepts as a ref name: no control characters, no forbidden punctuation, no empty or dotted
path segment, and no `.lock` segment suffix."""

from __future__ import annotations

from nwcore.domain.arguments.checks import exact_text, refused_by_value


@refused_by_value
def branch_valid(value: str) -> bool:
    text = exact_text(value, "branch_valid", "value")
    return (
        bool(text)
        and not text.startswith(("-", "/"))
        and not text.endswith(("/", "."))
        and not any(
            ord(character) < 33 or ord(character) == 127 or character in "~^:?*[\\"
            for character in text
        )
        and ".." not in text
        and "@{" not in text
        and all(
            part and not part.startswith(".") and not part.endswith(".lock")
            for part in text.split("/")
        )
    )
