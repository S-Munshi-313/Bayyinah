"""Store typed registration observations without changing existing evidence."""

from alembic import op
import sqlalchemy as sa

revision = "c2a020000021"
down_revision = "a2b002000020"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "registration_observations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("investigation_id", sa.Integer, nullable=False),
        sa.Column("evidence_id", sa.Integer, nullable=False),
        sa.Column("field", sa.String(32), nullable=False),
        sa.Column("value", sa.String(100), nullable=False),
        sa.Column("evidence_locator", sa.String(100), nullable=False),
        sa.Column("observed_at", sa.DateTime, nullable=False),
        sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
        sa.UniqueConstraint("evidence_id", "evidence_locator"),
    )
    op.create_index("ix_registration_observations_history", "registration_observations",
                    ["investigation_id", "observed_at", "id"])


def downgrade() -> None:
    op.drop_index("ix_registration_observations_history", table_name="registration_observations")
    op.drop_table("registration_observations")
