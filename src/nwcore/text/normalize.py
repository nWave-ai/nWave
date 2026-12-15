"""Line-end normalisation of text: every line end becomes a line feed, and trailing line feeds are dropped."""


def normalize(text: str) -> str:
    return text.replace("\r\n", "\n").replace("\r", "\n").rstrip("\n")
