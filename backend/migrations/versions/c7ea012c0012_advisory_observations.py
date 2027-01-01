"""Link advisory observations to preserved evidence and collection runs."""

import sqlalchemy as sa
from alembic import op

revision = "c7ea012c0012"
down_revision = "b4a01e11c001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "advisory_observations",
        sa.Column("evidence_id", sa.Integer, primary_key=True),
        sa.Column("investigation_id", sa.Integer, nullable=False),
        sa.Column("collection_run_id", sa.Integer, sa.ForeignKey("collection_runs.id"), nullable=False, unique=True),
        sa.Column("cve_id", sa.String(32), nullable=False),
        sa.Column("publication_status", sa.String(100), nullable=False),
        sa.Column("published_at", sa.DateTime, nullable=False),
        sa.Column("modified_at", sa.DateTime, nullable=False),
        sa.ForeignKeyConstraint(
            ["investigation_id", "evidence_id"],
            ["evidence.investigation_id", "evidence.id"],
        ),
    )
    op.create_index(
        "ix_advisory_observations_history", "advisory_observations",
        ["investigation_id", "cve_id", "modified_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_advisory_observations_history", table_name="advisory_observations")
    op.drop_table("advisory_observations")
