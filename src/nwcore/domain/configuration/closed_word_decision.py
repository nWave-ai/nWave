"""The decision on one tier's reading of a closed-word key: its word, no word, or the refusal it earns.

Pure and total over the reading it is given: it opens no file and reads no environment. The caller reads the tier and
passes the reading in, so the same reading always yields the same word or the same refusal.
"""

from __future__ import annotations

from typing import TYPE_CHECKING


if TYPE_CHECKING:
    from collections.abc import Callable

    from nwcore.configuration.closed_choice import ClosedChoice
    from nwcore.configuration.tier_reading import TierReading


def decide_word(
    choice: ClosedChoice,
    reading: TierReading,
    refusal: Callable[[str, str, str], BaseException],
) -> str | None:
    path = reading.source
    key = choice.key
    words = choice.words
    parent = key.split(".")[0]
    if reading.unknown:
        raise refusal(
            f"{path} cannot be read as a JSON object: {reading.defects[0].why}",
            f"a configuration file that cannot be read would silently change {choice.meaning}",
            f"fix {path} so that it holds one JSON object, or remove it",
        )
    if key in reading.refused and reading.refused[key] not in words:
        raise refusal(
            f"`{key}` in {path} is {reading.refused[key]!r}",
            f"{choice.meaning} cannot be applied while its value is not one of: {', '.join(words)}",
            f"set `{key}` in {path} to one of: {', '.join(words)}",
        )
    if reading.defects:
        raise refusal(
            f"`{parent}` in {path} is not an object",
            f"{choice.meaning} is declared inside a {parent} object",
            f'make `{parent}` in {path} an object such as {{"{key.split(".")[1]}": "{words[0]}"}}',
        )
    if key not in reading.values:
        return None
    word = reading.values[key]
    if word not in words:
        raise refusal(
            f"`{key}` in {path} is {word!r}",
            f"{choice.meaning} is one of: {', '.join(words)}",
            f"set `{key}` in {path} to one of: {', '.join(words)}",
        )
    return str(word)
