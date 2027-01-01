"""Record inventory request keys separately from canonical evidence."""

import sqlalchemy as sa
from alembic import op

revision = "e21000100022"
down_revision = "c2a020000021"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "inventory_import_requests",
        sa.Column("investigation_id", sa.Integer, primary_key=True),
        sa.Column("request_id", sa.String(36), primary_key=True),
        sa.Column("evidence_id", sa.Integer, nullable=False),
        sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
    )


def downgrade() -> None:
    op.drop_table("inventory_import_requests")
