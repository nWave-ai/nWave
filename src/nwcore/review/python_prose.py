"""Whether two versions of a Python file differ only in form: comments and docstrings, with nothing a tool reads in them.

Pure and total: the bytes of both versions are the only input, and every outcome is a value. The answer is None when the
difference is proven to be form, and otherwise the reason it is not.

Proof. Both versions parse; after the docstrings of the module, of every class and of every function are removed, the
abstract syntax trees are identical (comments never reach a tree). Three cases keep a comment or a docstring from being
form, because a tool reads it (the repository's own cases: argparse help taken from `__doc__` in scripts/, `# noqa` and
type comments read by its linters):
- a comment that carries a directive (noqa, type:, pragma, nosec, fmt:, pylint, ruff, mypy and the other tools'
  equivalents, a shebang, an encoding cookie) must be the same directive in the same place on both sides: linters, type
  checkers, coverage and the interpreter read it;
- a docstring that changed in a file that reads docstrings at run time (`__doc__`, `inspect.getdoc`, argparse help taken
  from `__doc__`, click or typer help, docopt, cmd.Cmd, pydoc): the changed text is what the run prints;
- a docstring that changed and holds a doctest example (`>>>`): a doctest run executes it.
"""

from __future__ import annotations

import ast
import io
import re
import tokenize
from bisect import bisect_right


DIRECTIVE = re.compile(
    r"noqa|type:|pragma|nosec|fmt:|pylint|ruff|mypy|pyright|pytype|isort|flake8|yapf|autopep8|bandit|"
    r"nosemgrep|noinspection|coding[:=]|-\*-",
    re.IGNORECASE,
)
SHEBANG = "#!"
DOCSTRING_READERS = re.compile(
    rb"__doc__|getdoc|get_docstring|cleandoc|\bclick\b|\btyper\b|\bdocopt\b|\bpydoc\b|cmd\.Cmd|\bhelp\("
)
DOCTEST_PROMPT = ">>>"
UNPARSABLE = (
    SyntaxError,
    ValueError,
    UnicodeDecodeError,
    tokenize.TokenError,
    RecursionError,
    OverflowError,
)

_Directive = tuple[str, bool, int]


def python_difference(old: bytes, new: bytes) -> str | None:
    """None when the two versions differ only in comments and docstrings that no tool reads; otherwise the reason.

    Total: a file too deep or too large for the parser or the tree dump is a reason, never an exception (default is refusal)."""
    try:
        return _difference(old, new)
    except (RecursionError, MemoryError) as error:
        return f"the file is too deeply nested or too large to compare ({type(error).__name__}), so nothing can be proven about it"


def _difference(old: bytes, new: bytes) -> str | None:
    try:
        old_tree, new_tree = ast.parse(old), ast.parse(new)
    except UNPARSABLE as error:
        return f"a version of the file does not parse as Python ({type(error).__name__}), so nothing can be proven about it"
    old_docs, new_docs = _strip_docstrings(old_tree), _strip_docstrings(new_tree)
    if ast.dump(old_tree) != ast.dump(new_tree):
        return "the syntax tree differs once docstrings and comments are removed: the code changed"
    try:
        old_directives, new_directives = (
            _directives(old, old_tree),
            _directives(new, new_tree),
        )
    except UNPARSABLE as error:
        return f"the comments of the file cannot be read ({type(error).__name__}), so nothing can be proven about them"
    if old_directives != new_directives:
        return (
            "a comment that carries a directive (noqa, type:, pragma, nosec, fmt:, pylint, ruff, mypy, a shebang or an "
            "encoding cookie) was added, removed, changed or moved: linters, type checkers and the interpreter read it"
        )
    if old_docs == new_docs:
        return None
    if DOCSTRING_READERS.search(old) or DOCSTRING_READERS.search(new):
        return "a docstring changed in a file that reads docstrings at run time (__doc__, getdoc, help(), click, typer, docopt, pydoc or cmd): the run prints it"
    if any(DOCTEST_PROMPT in text for text in (*old_docs, *new_docs)):
        return f"a docstring changed in a file whose docstrings hold a doctest example ({DOCTEST_PROMPT}): a doctest run executes it"
    return None


def _strip_docstrings(tree: ast.Module) -> tuple[str, ...]:
    """Removes the docstring of the module, of every class and of every function from the tree; returns them in tree order."""
    found: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(
            node, (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
        ):
            continue
        first = node.body[0] if node.body else None
        if (
            isinstance(first, ast.Expr)
            and isinstance(first.value, ast.Constant)
            and isinstance(first.value.value, str)
        ):
            found.append(first.value.value)
            del node.body[0]
    return tuple(found)


def _directives(source: bytes, tree: ast.Module) -> tuple[_Directive, ...]:
    """Each directive comment as (its text, whether code precedes it on its line, how many syntax nodes start on or before
    its line). The count places a comment against the code, not against line numbers, so a docstring that grows above it
    moves nothing."""
    starts = sorted(
        node.lineno for node in ast.walk(tree) if isinstance(node, (ast.stmt, ast.expr))
    )
    found: list[_Directive] = []
    for token in tokenize.tokenize(io.BytesIO(source).readline):
        if token.type != tokenize.COMMENT or not _is_directive(token):
            continue
        line = token.start[0]
        inline = token.line[: token.start[1]].strip() != ""
        found.append((token.string, inline, bisect_right(starts, line)))
    return tuple(found)


def _is_directive(token: tokenize.TokenInfo) -> bool:
    shebang = token.start[0] == 1 and token.string.startswith(SHEBANG)
    return shebang or DIRECTIVE.search(token.string) is not None
