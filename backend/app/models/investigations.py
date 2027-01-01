"""Investigation tables. Historical assertions retain their source rows."""

import sqlalchemy as sa

from app.db.base import Base

metadata = Base.metadata

investigations = sa.Table(
    "investigations", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("root_domain", sa.String(253), nullable=False),
    sa.Column("status", sa.String(12), nullable=False),
    sa.Column("created_at", sa.DateTime, nullable=False),
    sa.Column("archived_at", sa.DateTime, nullable=True),
    sa.CheckConstraint("status IN ('draft', 'ready')", name="ck_investigation_status"),
    sa.Index("ix_investigations_domain", "root_domain", "created_at", "id"),
)

deleted_investigation_ids = sa.Table(
    "deleted_investigation_ids", metadata,
    sa.Column("id", sa.Integer, primary_key=True, autoincrement=False),
)

scopes = sa.Table(
    "investigation_scopes", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.ForeignKey(investigations.c.id), nullable=False, unique=True),
    sa.Column("include_subdomains", sa.Boolean(create_constraint=True), nullable=False),
    sa.Column("confirmed_at", sa.DateTime, nullable=False),
    sa.Column("operator_label", sa.String(100), nullable=False),
    sa.Column("authorization_reference", sa.String(500), nullable=False),
    sa.UniqueConstraint("investigation_id", "id"),
)

evidence = sa.Table(
    "evidence", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.Integer, nullable=False),
    sa.Column("scope_id", sa.Integer, nullable=False),
    sa.Column("source_kind", sa.String(32), nullable=False),
    sa.Column("source_label", sa.String(100), nullable=False),
    sa.Column("source_event_key", sa.String(100), nullable=False),
    sa.Column("media_type", sa.String(100), nullable=False),
    sa.Column("payload_bytes", sa.LargeBinary, nullable=False),
    sa.Column("payload_sha256", sa.String(64), nullable=False),
    sa.Column("ingested_at", sa.DateTime, nullable=False),
    sa.Column("source_event_at", sa.DateTime, nullable=False),
    sa.ForeignKeyConstraint(["investigation_id", "scope_id"],
                            ["investigation_scopes.investigation_id", "investigation_scopes.id"]),
    sa.UniqueConstraint("investigation_id", "id"),
    sa.UniqueConstraint("investigation_id", "source_kind", "source_event_key"),
    sa.CheckConstraint("length(payload_bytes) > 0 AND length(payload_sha256) = 64", name="ck_evidence_payload"),
    sa.Index("ix_evidence_history", "investigation_id", "ingested_at", "id"),
)

entities = sa.Table(
    "entities", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.ForeignKey(investigations.c.id), nullable=False),
    sa.Column("kind", sa.String(16), nullable=False),
    sa.Column("canonical_value", sa.String(253), nullable=False),
    sa.UniqueConstraint("investigation_id", "id"),
    sa.UniqueConstraint("investigation_id", "kind", "canonical_value"),
    sa.CheckConstraint("kind IN ('domain', 'ip_address')", name="ck_entity_kind"),
)

observations = sa.Table(
    "observations", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.Integer, nullable=False),
    sa.Column("evidence_id", sa.Integer, nullable=False),
    sa.Column("subject_entity_id", sa.Integer, nullable=False),
    sa.Column("object_entity_id", sa.Integer, nullable=False),
    sa.Column("predicate", sa.String(32), nullable=False),
    sa.Column("evidence_locator", sa.String(100), nullable=False),
    sa.Column("extractor_version", sa.Integer, nullable=False),
    sa.Column("observed_at", sa.DateTime, nullable=False),
    sa.ForeignKeyConstraint(["investigation_id", "evidence_id"], ["evidence.investigation_id", "evidence.id"]),
    sa.ForeignKeyConstraint(["investigation_id", "subject_entity_id"], ["entities.investigation_id", "entities.id"]),
    sa.ForeignKeyConstraint(["investigation_id", "object_entity_id"], ["entities.investigation_id", "entities.id"]),
    sa.UniqueConstraint("investigation_id", "id"),
    sa.UniqueConstraint("evidence_id", "evidence_locator", "extractor_version"),
    sa.Index("ix_observations_history", "investigation_id", "subject_entity_id", "observed_at", "id"),
)

relationships = sa.Table(
    "relationships", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.Integer, nullable=False),
    sa.Column("source_observation_id", sa.Integer, nullable=False),
    sa.Column("relationship_type", sa.String(32), nullable=False),
    sa.Column("rule_version", sa.Integer, nullable=False),
    sa.ForeignKeyConstraint(["investigation_id", "source_observation_id"],
                            ["observations.investigation_id", "observations.id"]),
    sa.UniqueConstraint("investigation_id", "id"),
    sa.UniqueConstraint("source_observation_id", "relationship_type", "rule_version"),
)

findings = sa.Table(
    "findings", metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("investigation_id", sa.ForeignKey(investigations.c.id), nullable=False),
    sa.Column("rule_key", sa.String(32), nullable=False),
    sa.Column("rule_version", sa.Integer, nullable=False),
    sa.Column("input_fingerprint", sa.String(64), nullable=False),
    sa.Column("title", sa.String(200), nullable=False),
    sa.Column("verification_status", sa.String(16), nullable=False),
    sa.Column("verification_reason", sa.Text, nullable=False),
    sa.Column("created_at", sa.DateTime, nullable=False),
    sa.UniqueConstraint("investigation_id", "id"),
    sa.UniqueConstraint("investigation_id", "rule_key", "rule_version", "input_fingerprint"),
    sa.CheckConstraint("verification_status IN ('unverified', 'rule_verified')", name="ck_finding_verification"),
    sa.Index("ix_findings_history", "investigation_id", "created_at", "id"),
)

finding_relationships = sa.Table(
    "finding_relationships", metadata,
    sa.Column("investigation_id", sa.Integer, nullable=False),
    sa.Column("finding_id", sa.Integer, primary_key=True),
    sa.Column("relationship_id", sa.Integer, primary_key=True),
    sa.ForeignKeyConstraint(["investigation_id", "finding_id"], ["findings.investigation_id", "findings.id"]),
    sa.ForeignKeyConstraint(["investigation_id", "relationship_id"], ["relationships.investigation_id", "relationships.id"]),
    sa.Index("ix_finding_relationships_relationship", "relationship_id"),
)
