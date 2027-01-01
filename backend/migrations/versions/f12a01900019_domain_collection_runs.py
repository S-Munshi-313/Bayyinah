"""Attach domain collection runs to investigations."""

from alembic import op
import sqlalchemy as sa

revision = "f12a01900019"
down_revision = "8ae1c8400018"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "investigation_domain_runs",
        sa.Column("run_id", sa.Integer, sa.ForeignKey("collection_runs.id"), primary_key=True),
        sa.Column("investigation_id", sa.Integer, sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("request_id", sa.String(36), nullable=False),
        sa.Column("evidence_id", sa.Integer, nullable=True, unique=True),
        sa.Column("payload_is_extract", sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column("retry_not_before", sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
        sa.UniqueConstraint("investigation_id", "request_id"),
    )
    op.create_index("ix_domain_runs_history", "investigation_domain_runs", ["investigation_id", "run_id"])


def downgrade() -> None:
    op.drop_index("ix_domain_runs_history", table_name="investigation_domain_runs")
    op.drop_table("investigation_domain_runs")
