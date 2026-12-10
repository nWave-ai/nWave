"""The name of a value's class, read without running any method of the value or of its metaclass.

type(value).__name__ runs a metaclass property named __name__ when the metaclass defines one, so a refusal that names a
type could run code of the rejected value's class. The name is read from the base type descriptor instead, which stores
the class's own name and runs no metaclass method. Pure: no file, process, clock or environment is read here.
"""

from __future__ import annotations

from typing import cast


_CLASS_NAME = type.__dict__["__name__"]


def type_name(value: object) -> str:
    return cast("str", _CLASS_NAME.__get__(type(value)))
