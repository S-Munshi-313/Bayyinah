"""Case report settings. Existing investigations retain their original conclusion."""
import sqlalchemy as sa
from alembic import op

revision = "e25000100026"
down_revision = "e24000100025"


def upgrade():
    op.add_column("desk_cases", sa.Column("report", sa.JSON, nullable=False, server_default="{}"))


def downgrade():
    op.drop_column("desk_cases", "report")
