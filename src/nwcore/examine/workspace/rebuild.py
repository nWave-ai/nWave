"""How a refusal asks for the build: the candidate's declared build text, or a plain instruction."""


def rebuild(build, where="the candidate checkout"):
    """How a refusal asks for the build: the candidate's declared build text, or a plain instruction."""
    if build:
        return f"run {build} in {where}"
    return f"build the executable again in {where}"
