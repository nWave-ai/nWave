"""The release view's pure port: the types and rules that decide which release a card belongs to.

Pure: no git, no store, no clock, no I/O. A release is a published tag, not an epic: a card belongs to the release
candidate while its integration commit is not in the last published tag; Done holds the cards that the last tag
released; older releases are the history view; a card with no integration commit, or whose commit cannot be checked,
is could-not-verify and sits in neither. nwboard_workspaces.py answers the git questions; nwboard.py decides which cards
are integrated and writes the store.

This package is the documented pure port of the release view. The release laws in test_board_release_view.py import
from it, and the nwboard command line is the port for every behaviour. One type per file: a file holds one type and the
rules that act on it. Rules on plain values sit beside the type they concern.

Files:
  published_tag.py      PublishedTag: a v-tag of major, minor and patch numbers and nothing after
  release_number.py     ReleaseNumber: a phase or epic that names a release; theme_phase; refusal_for
  release_view.py       ReleaseView: candidate, done, history or could_not_verify
  placement.py          Placement: one card's view, and the tag that released it, checked at construction
  release_snapshot.py   ReleaseSnapshot: the views of one read, the boundary tags, the commits since the last tag
  containment_cache.py  ContainmentCache: git's containment answers, owned by the caller and passed in
  migration.py          migrate_release_numbers: clears release numbers from stored items, once
"""
