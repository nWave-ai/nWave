"""A version-4 handoff whose Tested row cites only a test file, stored in the nwdes 4.5.0 form.

4.5.0 kept a Tested row's citation as one string under `test`. A stored text with no `::` cites the
whole file, so it is read in memory as `test_path` with no `test`: the published bytes stay as they
are and the verbs that read the handoff can revise the record (nWave-ai/nWave#135).
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from nwdes import handoff
from nwdes.citation.citation import Citation
from nwdes.contracts import Built
from nwdes.shell import cli


CITED_FILE = "tests/test_search.py"
HANDOFF = "docs/feature/example/handoff.json"


def _published(**citation: str) -> bytes:
    """The bytes nwdes publishes for one closed slice whose only acceptance row is Tested with this citation."""
    document = {
        "schema": "nwdes.handoff",
        "version": 4,
        "scope": {"kind": "Feature", "id": "example"},
        "request": "F1",
        "work": {"size": "S", "value": "F2"},
        "counters": {"F": 9, "P": 1, "S": 1},
        "facts": {
            "F1": "Search the catalogue",
            "F2": "Find items",
            "F3": "A shopper finds an item by name",
            "F4": "Ranking of results",
            "F5": "Searching by name lists the matching item",
            "F6": "A shopper searches for lamp",
            "F7": "The lamp is listed",
            "F8": "The shopper sees the lamp",
            "F9": "The listing order changes",
        },
        "product": {
            "promises": [{"id": "P1", "kind": "Outcome", "text": "F3"}],
            "scope_out": ["F4"],
            "slices": [{"id": "S1", "observation": "F5", "promises": ["P1"]}],
        },
        "acceptance": {
            "S1": [
                {
                    "covers": ["P1"],
                    "stimulus": "F6",
                    "expected": "F7",
                    "user_result": "F8",
                    "disposition": {
                        "kind": "Tested",
                        "still_passes_if": "F9",
                        **citation,
                    },
                }
            ]
        },
    }
    text = json.dumps(document, sort_keys=True, indent=0, ensure_ascii=False)
    return (text + "\n").encode("utf-8")


STORED = _published(test=CITED_FILE)
CURRENT = _published(test_path=CITED_FILE)


@pytest.fixture
def repository(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """A repository root, the working directory, whose published handoff holds the stored form."""
    home = tmp_path / "home"
    home.mkdir()
    monkeypatch.setenv("HOME", str(home))
    monkeypatch.setenv("USERPROFILE", str(home))
    root = tmp_path / "repository"
    (root / HANDOFF).parent.mkdir(parents=True)
    (root / HANDOFF).write_bytes(STORED)
    monkeypatch.chdir(root)
    return root


def test_stored_citation_of_only_a_file_is_read_as_the_whole_file() -> None:
    read = handoff.inspect_handoff(STORED).result

    assert isinstance(read, Built), [defect.what for defect in read.defects]
    (row,) = read.value.acceptance["S1"]
    assert "test" not in row["disposition"]
    assert handoff.citation_of(row) == Citation(CITED_FILE)


def test_stored_citation_of_only_a_file_reads_as_the_current_form_does() -> None:
    assert handoff.parse(STORED) == handoff.parse(CURRENT)


def test_prompt_is_built_from_the_stored_handoff(repository: Path) -> None:
    code = cli.main(["prompt", "--role", "nw-solution-architect", "--handoff", HANDOFF])

    assert code == 0


@pytest.mark.parametrize(
    "verb",
    [("acceptance", "open", "--slice", "S1"), ("design", "open")],
    ids=["acceptance", "design"],
)
def test_open_from_current_revises_the_stored_handoff_and_keeps_its_bytes(
    verb: tuple[str, ...], repository: Path
) -> None:
    code = cli.main([*verb, "--feature", "example", "--from-current"])

    assert code == 0
    assert (repository / HANDOFF).read_bytes() == STORED


def test_closing_the_revision_publishes_the_row_in_the_current_form(
    repository: Path,
) -> None:
    scope = ("--feature", "example", "--slice", "S1")

    opened = cli.main(["acceptance", "open", *scope, "--from-current"])
    closed = cli.main(
        ["acceptance", "close", *scope, "--outcome", "accepted", "--diagnostic", "Kept"]
    )

    assert (opened, closed) == (0, 0)
    assert (repository / HANDOFF).read_bytes() == CURRENT
