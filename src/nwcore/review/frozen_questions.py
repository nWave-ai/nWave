"""The frozen review question catalog: the data nwcore ships, read once, and the rows each subject prints at a size.

The prompt builder, the answer verb, the verdict and the measure read the same rows from this module, so the rows a
prompt prints and the rows an answer is checked against come from one reader.
"""

from __future__ import annotations

from nwcore.result.outcome import Refused
from nwcore.review.printed_question_rows import printed_question_rows
from nwcore.review.questions_data import DOCUMENT
from nwcore.review.read_questions import read_questions
from nwcore.review.review_subject_lists import SUBJECT_LISTS


def _read():
    read = read_questions(DOCUMENT)
    if isinstance(read, Refused):
        raise RuntimeError(read.defects[0].what)
    return read.value


QUESTION_CATALOG = _read()


def printed_rows(subject, size=None):
    """The question rows a subject's reviewer prompt prints at this size, or at every size when None."""
    return printed_question_rows(QUESTION_CATALOG, SUBJECT_LISTS.get(subject, ()), size)
