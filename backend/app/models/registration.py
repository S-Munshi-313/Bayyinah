"""Typed attributes from public domain registration evidence."""

import sqlalchemy as sa

from app.db.base import Base

registration_observations = sa.Table(
    "registration_observations", Base.metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.Integer, nullable=False),
    sa.Column("evidence_id", sa.Integer, nullable=False),
    sa.Column("field", sa.String(32), nullable=False),
    sa.Column("value", sa.String(100), nullable=False),
    sa.Column("evidence_locator", sa.String(100), nullable=False),
    sa.Column("observed_at", sa.DateTime, nullable=False),
    sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
    sa.UniqueConstraint("evidence_id", "evidence_locator"),
    sa.Index("ix_registration_observations_history", "investigation_id", "observed_at", "id"),
)
