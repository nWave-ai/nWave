"""The candidate's own path, masked out of a probe's output before it is shown."""


def mask_candidate(data, candidate):
    return data.replace(candidate.encode(), b"<candidate>")
