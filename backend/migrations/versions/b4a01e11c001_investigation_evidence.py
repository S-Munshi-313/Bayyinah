"""Add investigation and evidence tables."""

from alembic import op
import sqlalchemy as sa

revision = "b4a01e11c001"
down_revision = "429668071534"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('investigations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('root_domain', sa.String(length=253), nullable=False),
        sa.Column('status', sa.String(length=12), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("status IN ('draft', 'ready')", name='ck_investigation_status'),
        sa.PrimaryKeyConstraint('id')
    )
    op.create_index('ix_investigations_domain', 'investigations', ['root_domain', 'created_at', 'id'], unique=False)
    op.create_table('entities',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('kind', sa.String(length=16), nullable=False),
        sa.Column('canonical_value', sa.String(length=253), nullable=False),
        sa.CheckConstraint("kind IN ('domain', 'ip_address')", name='ck_entity_kind'),
        sa.ForeignKeyConstraint(['investigation_id'], ['investigations.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('investigation_id', 'id'),
        sa.UniqueConstraint('investigation_id', 'kind', 'canonical_value')
    )
    op.create_table('findings',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('rule_key', sa.String(length=32), nullable=False),
        sa.Column('rule_version', sa.Integer(), nullable=False),
        sa.Column('input_fingerprint', sa.String(length=64), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('verification_status', sa.String(length=16), nullable=False),
        sa.Column('verification_reason', sa.Text(), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("verification_status IN ('unverified', 'rule_verified')", name='ck_finding_verification'),
        sa.ForeignKeyConstraint(['investigation_id'], ['investigations.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('investigation_id', 'id'),
        sa.UniqueConstraint('investigation_id', 'rule_key', 'rule_version', 'input_fingerprint')
    )
    op.create_index('ix_findings_history', 'findings', ['investigation_id', 'created_at', 'id'], unique=False)
    op.create_table('investigation_scopes',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('include_subdomains', sa.Boolean(create_constraint=True), nullable=False),
        sa.Column('confirmed_at', sa.DateTime(), nullable=False),
        sa.Column('operator_label', sa.String(length=100), nullable=False),
        sa.Column('authorization_reference', sa.String(length=500), nullable=False),
        sa.ForeignKeyConstraint(['investigation_id'], ['investigations.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('investigation_id'),
        sa.UniqueConstraint('investigation_id', 'id')
    )
    op.create_table('evidence',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('scope_id', sa.Integer(), nullable=False),
        sa.Column('source_kind', sa.String(length=32), nullable=False),
        sa.Column('source_label', sa.String(length=100), nullable=False),
        sa.Column('source_event_key', sa.String(length=100), nullable=False),
        sa.Column('media_type', sa.String(length=100), nullable=False),
        sa.Column('payload_bytes', sa.LargeBinary(), nullable=False),
        sa.Column('payload_sha256', sa.String(length=64), nullable=False),
        sa.Column('ingested_at', sa.DateTime(), nullable=False),
        sa.Column('source_event_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint('length(payload_bytes) > 0 AND length(payload_sha256) = 64', name='ck_evidence_payload'),
        sa.ForeignKeyConstraint(['investigation_id', 'scope_id'], ['investigation_scopes.investigation_id', 'investigation_scopes.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('investigation_id', 'id'),
        sa.UniqueConstraint('investigation_id', 'source_kind', 'source_event_key')
    )
    op.create_index('ix_evidence_history', 'evidence', ['investigation_id', 'ingested_at', 'id'], unique=False)
    op.create_table('observations',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('evidence_id', sa.Integer(), nullable=False),
        sa.Column('subject_entity_id', sa.Integer(), nullable=False),
        sa.Column('object_entity_id', sa.Integer(), nullable=False),
        sa.Column('predicate', sa.String(length=32), nullable=False),
        sa.Column('evidence_locator', sa.String(length=100), nullable=False),
        sa.Column('extractor_version', sa.Integer(), nullable=False),
        sa.Column('observed_at', sa.DateTime(), nullable=False),
        sa.ForeignKeyConstraint(['investigation_id', 'evidence_id'], ['evidence.investigation_id', 'evidence.id'], ),
        sa.ForeignKeyConstraint(['investigation_id', 'object_entity_id'], ['entities.investigation_id', 'entities.id'], ),
        sa.ForeignKeyConstraint(['investigation_id', 'subject_entity_id'], ['entities.investigation_id', 'entities.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('evidence_id', 'evidence_locator', 'extractor_version'),
        sa.UniqueConstraint('investigation_id', 'id')
    )
    op.create_index('ix_observations_history', 'observations', ['investigation_id', 'subject_entity_id', 'observed_at', 'id'], unique=False)
    op.create_table('relationships',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('source_observation_id', sa.Integer(), nullable=False),
        sa.Column('relationship_type', sa.String(length=32), nullable=False),
        sa.Column('rule_version', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['investigation_id', 'source_observation_id'], ['observations.investigation_id', 'observations.id'], ),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('investigation_id', 'id'),
        sa.UniqueConstraint('source_observation_id', 'relationship_type', 'rule_version')
    )
    op.create_table('finding_relationships',
        sa.Column('investigation_id', sa.Integer(), nullable=False),
        sa.Column('finding_id', sa.Integer(), nullable=False),
        sa.Column('relationship_id', sa.Integer(), nullable=False),
        sa.ForeignKeyConstraint(['investigation_id', 'finding_id'], ['findings.investigation_id', 'findings.id'], ),
        sa.ForeignKeyConstraint(['investigation_id', 'relationship_id'], ['relationships.investigation_id', 'relationships.id'], ),
        sa.PrimaryKeyConstraint('finding_id', 'relationship_id')
    )
    op.create_index('ix_finding_relationships_relationship', 'finding_relationships', ['relationship_id'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_finding_relationships_relationship', table_name='finding_relationships')
    op.drop_table('finding_relationships')
    op.drop_table('relationships')
    op.drop_index('ix_observations_history', table_name='observations')
    op.drop_table('observations')
    op.drop_index('ix_evidence_history', table_name='evidence')
    op.drop_table('evidence')
    op.drop_table('investigation_scopes')
    op.drop_index('ix_findings_history', table_name='findings')
    op.drop_table('findings')
    op.drop_table('entities')
    op.drop_index('ix_investigations_domain', table_name='investigations')
    op.drop_table('investigations')
