"""Link scoped collection runs to their retained evidence."""

import sqlalchemy as sa

from app.db.base import Base

domain_runs = sa.Table(
    "investigation_domain_runs", Base.metadata,
    sa.Column("run_id", sa.ForeignKey("collection_runs.id"), primary_key=True),
    sa.Column("investigation_id", sa.ForeignKey("investigations.id"), nullable=False),
    sa.Column("request_id", sa.String(36), nullable=False),
    sa.Column("evidence_id", sa.Integer, nullable=True, unique=True),
    sa.Column("payload_is_extract", sa.Boolean(), nullable=False, server_default=sa.false()),
    sa.Column("retry_not_before", sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
    sa.UniqueConstraint("investigation_id", "request_id"),
    sa.Index("ix_domain_runs_history", "investigation_id", "run_id"),
)
