"""Record when a roster scrape last moved a player to a new team.

Revision ID: 0032_player_team_changed_at
Revises: 0031_feedback
Create Date: 2026-12-06

`assert_player_team_matches_latest_game` uses it to tell a roster move (a
trade or signing he has not yet played under) from a team written by mistake.
Null until a roster scrape changes the player's team.

Rows the rosters already moved cannot be dated, so active players whose team
differs from their latest box score are stamped with the migration time:
since 0009 only the roster scrape changes a player's team.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0032_player_team_changed_at"
down_revision: str | Sequence[str] | None = "0031_feedback"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE source.players ADD COLUMN IF NOT EXISTS team_changed_at TIMESTAMP")
    op.execute(
        """
        WITH latest_game_logs AS (
            SELECT DISTINCT ON (player_id) player_id, team_id
            FROM source.player_game_logs
            ORDER BY player_id, game_date DESC, game_id DESC
        )
        UPDATE source.players
        SET team_changed_at = NOW()
        FROM latest_game_logs
        WHERE
            players.player_id = latest_game_logs.player_id
            AND players.is_active
            AND players.team_id IS DISTINCT FROM latest_game_logs.team_id
            AND players.team_changed_at IS NULL
        """
    )


def downgrade() -> None:
    op.execute("ALTER TABLE source.players DROP COLUMN IF EXISTS team_changed_at")
