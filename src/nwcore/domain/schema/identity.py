"""Identity allocation: a fresh identity is the kind and the next number; one fact text is interned once."""

from nwcore.record.record import Record


def issue(counters, kind):
    number = counters.get(kind, 0) + 1
    return f"{kind}{number}", Record((*counters.items(), (kind, number)))


def intern(facts, counters, text, kind):
    existing = next(
        (identity for identity, value in facts.items() if value == text), None
    )
    if existing:
        return existing, facts, counters
    identity, issued = issue(counters, kind)
    return identity, Record((*facts.items(), (identity, text))), issued
