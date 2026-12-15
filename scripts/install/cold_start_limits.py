"""Time allowed for a probe that starts a Python interpreter cold.

A cold start on a slow or managed machine (antivirus scanning, network home)
can take well over ten seconds; a shorter limit fails an install that would
have succeeded. Every probe of that class reads this one value and refuses
through the same WHAT, WHY and HOW text, so a timeout is always told as a
timeout and always says that running the installer again is safe.
"""

COLD_START_PROBE_TIMEOUT_SECONDS = 120
RETRY_IS_SAFE = "Running the installer again is safe."


def cold_start_timeout(command: str, detail: str = "") -> tuple[str, str, str]:
    """Return the WHAT, WHY and HOW of a probe that did not finish in time."""
    seconds = COLD_START_PROBE_TIMEOUT_SECONDS
    return (
        f"{command} did not finish within {seconds} seconds.",
        f"The probe allows {seconds} seconds for a cold start, and it expired.{detail}",
        f"{RETRY_IS_SAFE} If it expires again, run the installer with an interpreter "
        "that starts faster.",
    )


def cold_start_timeout_text(command: str, detail: str = "") -> str:
    """Return the three refusal lines of a probe that did not finish in time."""
    what, why, how = cold_start_timeout(command, detail)
    return f"WHAT: {what}\nWHY: {why}\nHOW: {how}"
