"""Add software inventory observations."""

import sqlalchemy as sa
from alembic import op

revision = "d2a10f130013"
down_revision = "c7ea012c0012"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "software_inventory_observations",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("investigation_id", sa.Integer, nullable=False),
        sa.Column("evidence_id", sa.Integer, nullable=False),
        sa.Column("asset_entity_id", sa.Integer, nullable=False),
        sa.Column("item_index", sa.Integer, nullable=False),
        sa.Column("vendor", sa.String(100), nullable=True),
        sa.Column("product", sa.String(150), nullable=False),
        sa.Column("version", sa.String(100), nullable=True),
        sa.ForeignKeyConstraint(
            ["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"],
        ),
        sa.ForeignKeyConstraint(
            ["investigation_id", "asset_entity_id"], ["entities.investigation_id", "entities.id"],
        ),
        sa.UniqueConstraint("evidence_id", "item_index"),
        sa.CheckConstraint("item_index >= 0", name="ck_inventory_item_index"),
    )
    op.create_index("ix_inventory_history", "software_inventory_observations", ["investigation_id", "id"])


def downgrade() -> None:
    op.drop_index("ix_inventory_history", table_name="software_inventory_observations")
    op.drop_table("software_inventory_observations")
