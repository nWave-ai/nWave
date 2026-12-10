from __future__ import annotations

from dataclasses import dataclass


SECONDS_PER_DAY = 86400
SECONDS_PER_HOUR = 60 * 60
# Days from 0000-03-01 to 1970-01-01, in the proleptic Gregorian calendar (Howard Hinnant's civil-date algorithm).
DAYS_FROM_CIVIL_ORIGIN = 719468
DAYS_PER_ERA = 146097


@dataclass(frozen=True)
class RatifiedAt:
    """The whole UTC second, counted from the epoch, at which an operator ratified."""

    epoch_seconds: int

    @property
    def text(self) -> str:
        """The stamp as YYYY-MM-DDTHH:MM:SSZ, the form the ratification record reads. Years 1 to 9999 only, as before:
        outside them the stamp is refused with the same message the calendar gave."""
        days, seconds = divmod(self.epoch_seconds, SECONDS_PER_DAY)
        year, month, day = _civil_date(days)
        if not 1 <= year <= 9999:
            raise ValueError(f"year {year} is out of range")
        hour, rest = divmod(seconds, SECONDS_PER_HOUR)
        minute, second = divmod(rest, 60)
        return f"{year}-{month:02d}-{day:02d}T{hour:02d}:{minute:02d}:{second:02d}Z"


def _civil_date(days_since_epoch: int) -> tuple[int, int, int]:
    """The (year, month, day) of a day count from 1970-01-01, by the proleptic Gregorian calendar."""
    shifted = days_since_epoch + DAYS_FROM_CIVIL_ORIGIN
    era = shifted // DAYS_PER_ERA
    day_of_era = shifted - era * DAYS_PER_ERA
    year_of_era = (
        day_of_era - day_of_era // 1460 + day_of_era // 36524 - day_of_era // 146096
    ) // 365
    day_of_year = day_of_era - (
        365 * year_of_era + year_of_era // 4 - year_of_era // 100
    )
    shifted_month = (5 * day_of_year + 2) // 153
    day = day_of_year - (153 * shifted_month + 2) // 5 + 1
    month = shifted_month + 3 if shifted_month < 10 else shifted_month - 9
    year = year_of_era + era * 400 + (month <= 2)
    return year, month, day
