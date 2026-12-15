LINE_BOUNDARIES = "\x00\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029"


def local_path(path: str) -> bool:
    return (
        isinstance(path, str)
        and bool(path)
        and path == path.strip()
        and not path.startswith(("/", "\\"))
        and "\\" not in path
        and not any(character in path for character in LINE_BOUNDARIES)
        and all(segment not in ("", ".", "..") for segment in path.split("/"))
    )
