"""The text boundary of the lane-open family: the only place where a value of unknown type becomes text, and where a value is
checked by its exact type before anything else is done with it.

The rule of this module, which the AST law in tests/nwcore/lane/open checks for every module of the family:

- A value is never formatted (repr, str, format, !r, f-strings, %), compared (==, in) or tested for truth until it has
  been checked by its exact type, or it is a literal. Every formatted value is a literal or the output of safe_text.
- safe_text reads an exception through the base class descriptors, so a subclass cannot run code while it is read.
- The checks never call a method of the value or of its class: type(value) and the descriptors of the base classes are
  the only things read.

Still passes if: a new conversion to text is added in another module without safe_text; the AST law names the conversions
of the family (repr, str, format, ascii, !r, f-strings, the format method, %) and fails on any whose operand is not a
literal or safe_text.
"""

from __future__ import annotations

from pathlib import PosixPath, PurePosixPath, PureWindowsPath, WindowsPath
from types import GeneratorType
from typing import TYPE_CHECKING, Any, TypeGuard


if TYPE_CHECKING:
    from pathlib import PurePath


_PATH_TYPES = (PosixPath, WindowsPath, PurePosixPath, PureWindowsPath)
# The qualified name of a class and the message slots of the base exception classes, read from the base classes, so
# that no override in a subclass or in a metaclass can answer for them.
_QUALNAME = type.__dict__["__qualname__"]
_ARGS = BaseException.__dict__["args"]
_STRERROR = OSError.__dict__["strerror"]


def _class_name(kind: type) -> str:
    name = _QUALNAME.__get__(kind, type)
    return name if type(name) is str else "an unnamed type"


def _exception_text(value: BaseException, kind: type) -> str:
    if issubclass(kind, OSError):
        strerror = _STRERROR.__get__(value, kind)
        if type(strerror) is str and strerror != "":
            return strerror
    args = _ARGS.__get__(value, kind)
    if (
        type(args) is tuple
        and len(args) == 1
        and type(args[0]) is str
        and args[0] != ""
    ):
        return args[0]
    return "an error of type " + _class_name(kind) + " with no readable message"


def safe_text(value: object) -> str:
    """The text of any value, built without calling a method of the value or of its class.

    An exact text is its own text; an exact path is its POSIX form; an exception is its message when that message is an
    exact text; any other value is named by its type. Every text the family writes for a value of unknown type, and every
    value it formats, comes from this function.
    """
    kind = type(value)
    if kind is str:
        return value
    if any(kind is path_kind for path_kind in _PATH_TYPES):
        return value.as_posix()
    if issubclass(kind, BaseException):
        return _exception_text(value, kind)
    return "a value of type " + _class_name(kind)


def is_path(value: object) -> TypeGuard[PurePath]:
    """True when value is a path of an exact pathlib type; a subclass of a path is not a path here and is refused."""
    return any(type(value) is kind for kind in _PATH_TYPES)


def text_or_none(value: object) -> str | None:
    """The value when it is an exact text, else None. A port text is read through this before any other use."""
    return value if type(value) is str else None


def exact_bool(value: object, role: str) -> bool:
    """The value when it is an exact bool; any other value is a programming error about the port that returned it."""
    if type(value) is bool:
        return value
    raise TypeError(
        "WHAT: the "
        + safe_text(role)
        + " is "
        + safe_text(value)
        + ", not a bool. WHY: the lane open decides on a bool a port returns and on no other value. "
        "HOW: make the port return a bool."
    )


def _is_kind(value: object, kinds: tuple[type, ...]) -> bool:
    return any(type(value) is kind for kind in kinds)


def _kind_names(kinds: tuple[type, ...]) -> str:
    return ", ".join(_class_name(kind) for kind in kinds)


def type_name_of(value: object) -> str:
    """The name of the type of value, read from the type: no method of the value runs. It is the only text a failure of an
    unknown type is given."""
    return _class_name(type(value))


def exact_value(value: object, *kinds: type) -> Any:
    """The value when its exact type is one of kinds; any other value is a programming error about the port that returned it.
    Membership is by the identity of the type, so no method of the value or of its class runs."""
    if _is_kind(value, kinds):
        return value
    raise TypeError(
        "WHAT: a port answered a value of type "
        + type_name_of(value)
        + ", which is not one of "
        + _kind_names(kinds)
        + ". "
        "WHY: the lane open checks each port answer by its exact type before it uses it. "
        "HOW: make the port answer with one of those types."
    )


def exact_path_or(value: object, *kinds: type) -> Any:
    """The value when it is a path of an exact pathlib type, or of one of kinds; any other value is a programming error."""
    if is_path(value) or _is_kind(value, kinds):
        return value
    raise TypeError(
        "WHAT: a port answered a value of type "
        + type_name_of(value)
        + ", which is neither a path nor one of "
        + _kind_names(kinds)
        + ". "
        "WHY: the lane open uses a port's path only after its type is checked. "
        "HOW: make the port answer with a pathlib path."
    )


def exact_listing(value: object) -> tuple[object, ...]:
    """The entries of a directory listing a port returned as a generator, read to a tuple; any other value is a programming
    error."""
    if type(value) is not GeneratorType:
        raise TypeError(
            "WHAT: a port answered a value of type "
            + type_name_of(value)
            + ", not a directory listing. WHY: the lane open reads a listing only in the form iterdir gives. "
            "HOW: make the port answer with the iterator of a directory."
        )
    return tuple(value)


def require_record(value: object, expected: type, role: str) -> None:
    """Raises a TypeError, with what, why and how, when value is not the record the open reads by its exact type."""
    if type(value) is not expected:
        raise TypeError(
            "WHAT: the "
            + safe_text(role)
            + " is "
            + safe_text(value)
            + ", not "
            + safe_text(_class_name(expected))
            + ". WHY: the lane open reads the "
            + safe_text(role)
            + " by its exact type and accepts no other shape. HOW: pass a "
            + safe_text(_class_name(expected))
            + " built with its constructor or its of() method."
        )


def require_fact_name(name: object) -> str:
    """The name of one fact, once it is known to be text; a name that is not text is a programming error, refused without
    being formatted, compared or tested for truth."""
    if type(name) is not str:
        raise TypeError(
            "WHAT: the fact name is "
            + safe_text(name)
            + ", not text. WHY: a fact is found by its name, and only text names one. "
            "HOW: pass the name of the fact as text."
        )
    return name


def require_kind(value: object, expected: type, role: str) -> None:
    """Raises a TypeError when a record's kind is not a member of the declared enumeration."""
    if type(value) is not expected:
        raise TypeError(
            "WHAT: the "
            + safe_text(role)
            + " is "
            + safe_text(value)
            + ", not a member of "
            + safe_text(_class_name(expected))
            + ". WHY: a record names its kind by a member of the declared kinds only. HOW: pass a "
            + safe_text(_class_name(expected))
            + " member."
        )


def check_facts(facts: object, owner: str) -> None:
    """Raises a TypeError when the facts of a record are not a tuple of (text name, value) pairs. The names are checked
    once, here, so every later lookup compares exact texts only."""
    if type(facts) is not tuple:
        raise TypeError(
            "WHAT: the facts of the "
            + safe_text(owner)
            + " are "
            + safe_text(facts)
            + ", not a tuple. WHY: a record holds its facts as a tuple of pairs. "
            "HOW: pass the facts as a tuple of (name, value) pairs."
        )
    for pair in facts:
        if type(pair) is not tuple or len(pair) != 2 or type(pair[0]) is not str:
            raise TypeError(
                "WHAT: a fact of the "
                + safe_text(owner)
                + " is "
                + safe_text(pair)
                + ", not a (name, value) pair of text. WHY: a fact is found by a text name. "
                "HOW: build each fact as a pair whose first item is text."
            )
