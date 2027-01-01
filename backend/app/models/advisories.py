"""Typed advisory observations backed by investigation evidence."""

import sqlalchemy as sa

from app.db.base import Base

advisory_observations = sa.Table(
    "advisory_observations",
    Base.metadata,
    sa.Column("evidence_id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.Integer, nullable=False),
    sa.Column("collection_run_id", sa.ForeignKey("collection_runs.id"), nullable=False, unique=True),
    sa.Column("cve_id", sa.String(32), nullable=False),
    sa.Column("publication_status", sa.String(100), nullable=False),
    sa.Column("published_at", sa.DateTime, nullable=False),
    sa.Column("modified_at", sa.DateTime, nullable=False),
    sa.ForeignKeyConstraint(
        ["investigation_id", "evidence_id"],
        ["evidence.investigation_id", "evidence.id"],
    ),
    sa.Index("ix_advisory_observations_history", "investigation_id", "cve_id", "modified_at"),
)

investigation_advisory_runs = sa.Table(
    "investigation_advisory_runs", Base.metadata,
    sa.Column("run_id", sa.ForeignKey("collection_runs.id"), primary_key=True),
    sa.Column("investigation_id", sa.ForeignKey("investigations.id"), nullable=False),
    sa.Index("ix_investigation_advisory_runs", "investigation_id", "run_id"),
)
