from __future__ import annotations

from nwcore.text.escaping import escaped


def render_adr_list(rows):
    """One Markdown list row per ADR row: '- KEY title — status'; 'None.' when there are no rows."""
    return (
        "".join(
            f"- {escaped(row['key'])} {escaped(row['title'])} — {row['status']}\n"
            for row in rows
        )
        or "None.\n"
    )
