"""Reserve deleted IDs and track investigation-owned advisory runs."""

import sqlalchemy as sa
from alembic import op

revision = "a2b002000020"
down_revision = "f12a01900019"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "deleted_investigation_ids",
        sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
    )
    op.create_table(
        "investigation_advisory_runs",
        sa.Column("run_id", sa.Integer, sa.ForeignKey("collection_runs.id"), primary_key=True),
        sa.Column("investigation_id", sa.Integer, sa.ForeignKey("investigations.id"), nullable=False),
    )
    op.create_index("ix_investigation_advisory_runs", "investigation_advisory_runs", ["investigation_id", "run_id"])
    # Existing completed advisory evidence already records its run ownership.
    op.execute(
        "INSERT INTO investigation_advisory_runs (run_id, investigation_id) "
        "SELECT collection_run_id, investigation_id FROM advisory_observations"
    )


def downgrade() -> None:
    op.drop_index("ix_investigation_advisory_runs", table_name="investigation_advisory_runs")
    op.drop_table("investigation_advisory_runs")
    op.drop_table("deleted_investigation_ids")
