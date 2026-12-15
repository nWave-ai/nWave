"""The question lists each review subject answers. A subject is the thing a reviewer judges; each subject reads the list its
reviewer prompt binds, so the list of a prompt and the list the answer check reads are the same by construction.

An oracle review answers the tests list; a candidate or slice review answers the code list; a design review answers the
architecture list; a requirements review answers the requirements list. A subject that is not a key holds no question list (it answers nothing through the list).
"""

from __future__ import annotations

from types import MappingProxyType

from nwcore.review.question_list import QuestionList


SUBJECT_LISTS = MappingProxyType(
    {
        "oracle": (QuestionList.TESTS,),
        "candidate": (QuestionList.CODE,),
        "slice": (QuestionList.CODE,),
        "design": (QuestionList.ARCHITECTURE,),
        "requirements": (QuestionList.REQUIREMENTS,),
        "refactor": (QuestionList.REFACTOR,),
        "fix": (QuestionList.FIX,),
    }
)
