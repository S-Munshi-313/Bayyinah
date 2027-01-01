"""Inventory observations sourced from an imported document."""

import sqlalchemy as sa

from app.db.base import Base

software_inventory = sa.Table(
    "software_inventory_observations",
    Base.metadata,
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
    sa.Index("ix_inventory_history", "investigation_id", "id"),
)

inventory_import_requests = sa.Table(
    "inventory_import_requests", Base.metadata,
    sa.Column("investigation_id", sa.Integer, primary_key=True),
    sa.Column("request_id", sa.String(36), primary_key=True),
    sa.Column("evidence_id", sa.Integer, nullable=False),
    sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
)

saved_assessments = sa.Table(
    "saved_software_assessments", Base.metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.ForeignKey("investigations.id"), nullable=False),
    sa.Column("inventory_id", sa.ForeignKey("software_inventory_observations.id"), nullable=False),
    sa.Column("revision_id", sa.ForeignKey("advisory_sync_revisions.id"), nullable=False),
    sa.Column("identity", sa.String(203), nullable=False),
    sa.Column("rule", sa.String(60), nullable=False),
    sa.Column("saved_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("result", sa.JSON, nullable=False),
    sa.UniqueConstraint("investigation_id", "inventory_id", "revision_id", "identity", "rule",
                        name="uq_saved_software_assessment"),
    sa.Index("ix_saved_software_assessment_history", "investigation_id", "id"),
)
