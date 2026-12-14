"""The environment a declared command or suite is started with: the caller's PATH and LANG, and the scratch folder of the
workspace as both HOME and TMPDIR. The one definition of the keys and defaults, read by the probe and by the suites; the
caller reads its own variables and passes them in, so each read stays where it was measured."""


def command_environment(
    path: str | None, lang: str | None, scratch: str
) -> tuple[tuple[str, str], ...]:
    return (
        ("PATH", "" if path is None else path),
        ("LANG", "C.UTF-8" if lang is None else lang),
        ("HOME", scratch),
        ("TMPDIR", scratch),
    )
