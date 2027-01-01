"""Add independent investigation desks without changing original scope or evidence."""
from alembic import op
import sqlalchemy as sa

from app.models.desk import desk_v1

revision = "e24000100025"
down_revision = "e23000100024"
branch_labels = depends_on = None


def schema():
    meta = sa.MetaData()
    sa.Table("investigations", meta, sa.Column("id", sa.Integer, primary_key=True))
    return desk_v1(meta)


def upgrade():
    for table in schema():
        table.create(op.get_bind())
    op.execute("""
        INSERT INTO desk_cases
        (id, domain_id, title, objective, conclusion, demo, archived, created, updated, revision, camera)
        SELECT 'domain-' || id, id, root_domain, '', '', 0, archived_at IS NOT NULL,
               strftime('%Y-%m-%dT%H:%M:%fZ', created_at),
               strftime('%Y-%m-%dT%H:%M:%fZ', created_at), 0, '{}'
        FROM investigations
    """)


def downgrade():
    for table in reversed(schema()):
        table.drop(op.get_bind())
