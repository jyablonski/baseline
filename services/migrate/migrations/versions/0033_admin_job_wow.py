"""Allow a `wow` admin job: build the WoW raid reports on demand from /admin.

Revision ID: 0033_admin_job_wow
Revises: 0032_player_team_changed_at
Create Date: 2026-12-19

The runner maps it to `make prod-wow` (decision 0018). Downgrade deletes any
`wow` rows first, since the narrower constraint would reject them.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0033_admin_job_wow"
down_revision: str | Sequence[str] | None = "0032_player_team_changed_at"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("ALTER TABLE source.admin_jobs DROP CONSTRAINT IF EXISTS admin_jobs_job_type_check")
    op.execute(
        """
        ALTER TABLE source.admin_jobs ADD CONSTRAINT admin_jobs_job_type_check
            CHECK (job_type IN ('scrape', 'dbt', 'ml', 'refresh', 'wow'))
        """
    )


def downgrade() -> None:
    op.execute("DELETE FROM source.admin_jobs WHERE job_type = 'wow'")
    op.execute("ALTER TABLE source.admin_jobs DROP CONSTRAINT IF EXISTS admin_jobs_job_type_check")
    op.execute(
        """
        ALTER TABLE source.admin_jobs ADD CONSTRAINT admin_jobs_job_type_check
            CHECK (job_type IN ('scrape', 'dbt', 'ml', 'refresh'))
        """
    )
