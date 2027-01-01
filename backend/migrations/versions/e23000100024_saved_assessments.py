"""Save evidence-backed software assessments."""

import sqlalchemy as sa
from alembic import op

revision = "e23000100024"
down_revision = "e22000100023"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "saved_software_assessments",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("investigation_id", sa.Integer, sa.ForeignKey("investigations.id"), nullable=False),
        sa.Column("inventory_id", sa.Integer, sa.ForeignKey("software_inventory_observations.id"), nullable=False),
        sa.Column("revision_id", sa.Integer, sa.ForeignKey("advisory_sync_revisions.id"), nullable=False),
        sa.Column("identity", sa.String(203), nullable=False),
        sa.Column("rule", sa.String(60), nullable=False),
        sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("result", sa.JSON, nullable=False),
        sa.UniqueConstraint("investigation_id", "inventory_id", "revision_id", "identity", "rule",
                            name="uq_saved_software_assessment"),
    )
    op.create_index("ix_saved_software_assessment_history", "saved_software_assessments",
                    ["investigation_id", "id"])


def downgrade():
    op.drop_index("ix_saved_software_assessment_history", table_name="saved_software_assessments")
    op.drop_table("saved_software_assessments")
