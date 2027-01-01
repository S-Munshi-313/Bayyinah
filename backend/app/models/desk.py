"""Investigation Desk v1 schema. Keep the v1 factory stable for Alembic."""
import sqlalchemy as sa

from app.db.base import Base


def desk_v1(meta):
    cases = sa.Table(
        "desk_cases", meta,
        sa.Column("id", sa.String(36), primary_key=True),
        sa.Column("domain_id", sa.ForeignKey("investigations.id", ondelete="SET NULL"), unique=True),
        sa.Column("title", sa.String(160), nullable=False),
        sa.Column("objective", sa.Text, nullable=False),
        sa.Column("conclusion", sa.Text, nullable=False),
        sa.Column("demo", sa.Boolean, nullable=False),
        sa.Column("archived", sa.Boolean, nullable=False),
        sa.Column("created", sa.String(40), nullable=False),
        sa.Column("updated", sa.String(40), nullable=False, index=True),
        sa.Column("revision", sa.Integer, nullable=False),
        sa.Column("camera", sa.JSON, nullable=False),
    )
    cards = sa.Table(
        "desk_cards", meta,
        sa.Column("case_id", sa.ForeignKey(cases.c.id, ondelete="CASCADE"), primary_key=True),
        sa.Column("id", sa.String(48), primary_key=True),
        sa.Column("original", sa.JSON, nullable=False),
        sa.Column("digest", sa.String(64), nullable=False),
        sa.Column("created", sa.String(40), nullable=False),
        sa.Column("updated", sa.String(40), nullable=False),
        sa.Column("details", sa.JSON, nullable=False),
        sa.Column("layout", sa.JSON, nullable=False),
        sa.Column("removed", sa.Boolean, nullable=False),
    )
    links = sa.Table(
        "desk_links", meta,
        sa.Column("case_id", sa.ForeignKey(cases.c.id, ondelete="CASCADE"), primary_key=True),
        sa.Column("id", sa.String(48), primary_key=True),
        sa.Column("source", sa.String(48), nullable=False),
        sa.Column("target", sa.String(48), nullable=False),
        sa.Column("label", sa.String(120), nullable=False),
        sa.Column("kind", sa.String(16), nullable=False),
        sa.Column("description", sa.Text, nullable=False),
        sa.ForeignKeyConstraint(["case_id", "source"], ["desk_cards.case_id", "desk_cards.id"]),
        sa.ForeignKeyConstraint(["case_id", "target"], ["desk_cards.case_id", "desk_cards.id"]),
        sa.CheckConstraint("source <> target"),
    )
    files = sa.Table(
        "desk_files", meta,
        sa.Column("case_id", sa.ForeignKey(cases.c.id, ondelete="CASCADE"), primary_key=True),
        sa.Column("digest", sa.String(64), primary_key=True),
        sa.Column("media", sa.String(32), nullable=False),
        sa.Column("name", sa.String(180), nullable=False),
        sa.Column("content", sa.LargeBinary, nullable=False),
        sa.Column("created", sa.String(40), nullable=False),
    )
    history = sa.Table(
        "desk_history", meta,
        sa.Column("case_id", sa.ForeignKey(cases.c.id, ondelete="CASCADE"), primary_key=True),
        sa.Column("revision", sa.Integer, primary_key=True),
        sa.Column("at", sa.String(40), nullable=False),
        sa.Column("changes", sa.JSON, nullable=False),
    )
    return cases, cards, links, files, history


cases, cards, links, files, history = desk_v1(Base.metadata)
cases.append_column(sa.Column("report", sa.JSON, nullable=False, server_default="{}"))
cases.append_column(sa.Column("annotations", sa.JSON, nullable=False, server_default="[]"))
