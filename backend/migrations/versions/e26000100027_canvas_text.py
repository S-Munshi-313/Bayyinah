"""Keep canvas annotations separate from evidence and report fields."""
import sqlalchemy as sa
from alembic import op

revision = "e26000100027"
down_revision = "e25000100026"


def upgrade():
    op.add_column("desk_cases", sa.Column("annotations", sa.JSON, nullable=False, server_default="[]"))


def downgrade():
    op.drop_column("desk_cases", "annotations")
