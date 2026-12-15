"""An acceptance table: each row's locator or owner and the requirements it covers, grouped under the test file it names.

The schema carries the row keys and the vocabulary, so this module names no record of its own. Narrative stays in the
acceptance document.
"""

from __future__ import annotations

import posixpath
from functools import partial
from itertools import groupby

from nwcore.text.escaping import escaped
from nwcore.text.inline_code import inline


def test_label(schema, disposition):
    """The file a Tested row names, and the test name it gives when there is one."""
    test = disposition.get(schema.test_key)
    if test is None:
        return disposition[schema.test_path_key]
    return disposition[schema.test_path_key] + " " + test


def acceptance_row(schema, row, label=None):
    disposition = row[schema.row_key]
    if label is None:
        label = (
            inline(test_label(schema, disposition))
            if disposition[schema.kind_key] == schema.tested_kind
            else schema.not_tested_label + " " + inline(disposition[schema.owner_key])
        )
    return (
        label
        + " "
        + (",".join(map(escaped, row.get(schema.covers_key, ()))) or "None.")
        + (
            " "
            + schema.obligations_key
            + " "
            + ",".join(map(escaped, disposition[schema.obligations_key]))
            if disposition.get(schema.obligations_key)
            else ""
        )
        + "\n"
    )


def test_path_key(schema, row):
    """The file a Tested row names when it also names a test; rows sharing it are listed under it."""
    disposition = row[schema.row_key]
    if (
        disposition[schema.kind_key] != schema.tested_kind
        or disposition.get(schema.test_key) is None
    ):
        return None
    return disposition[schema.test_path_key]


def name_stem(names):
    """The stem the names of one file share, cut at a word boundary; empty when a name is the stem."""
    common = posixpath.commonprefix(names)
    stem = common[: common.rfind("_") + 1]
    return stem if all(len(name) > len(stem) for name in names) else ""


def acceptance_group(schema, test_path, rows):
    if test_path is None or len(rows) == 1:
        return "".join(acceptance_row(schema, row) for row in rows)
    names = tuple(row[schema.row_key][schema.test_key] for row in rows)
    stem = name_stem(names)
    heading = test_path if not stem else test_path + " " + stem
    return (
        "Test file "
        + inline(heading)
        + ":\n"
        + "".join(
            "  " + acceptance_row(schema, row, inline(name[len(stem) :]))
            for row, name in zip(rows, names, strict=True)
        )
    )


def acceptance_rows(schema, rows):
    """Print locator/owner and covers only; narrative stays in the acceptance document."""
    return (
        "".join(
            acceptance_group(schema, test_path, tuple(group))
            for test_path, group in groupby(rows, partial(test_path_key, schema))
        )
        if rows
        else schema.empty_text
    )
