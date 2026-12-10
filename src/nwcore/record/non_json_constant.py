"""Raised by the decoder for NaN, Infinity or -Infinity; it carries the token name only."""


class NonJsonConstant(ValueError):
    def __init__(self, name: str):
        super().__init__(name)
        self.name = name
