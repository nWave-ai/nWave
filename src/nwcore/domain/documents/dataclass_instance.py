"""The structural type of a dataclass instance, for binding a type variable to a dataclass without importing typeshed.

The class is the one the dataclass decorator gives every dataclass: the field table it writes on the class. A type
checker reads it as the same structure as the typeshed type, and nwcore imports nothing outside the standard library.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Any, ClassVar, Protocol


if TYPE_CHECKING:
    from dataclasses import Field


class DataclassInstance(Protocol):
    __dataclass_fields__: ClassVar[dict[str, Field[Any]]]
