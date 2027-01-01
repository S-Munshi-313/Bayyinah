"""Add a reversible archive marker to investigations."""

from alembic import op
import sqlalchemy as sa

revision = "8ae1c8400018"
down_revision = "d2a10f130013"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("investigations", sa.Column("archived_at", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("investigations", "archived_at")
