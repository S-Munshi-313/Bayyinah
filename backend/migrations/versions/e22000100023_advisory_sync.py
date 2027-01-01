"""Preserve NVD sync checkpoints, original pages and revision provenance."""

import sqlalchemy as sa
from alembic import op

revision = "e22000100023"
down_revision = "e21000100022"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "advisory_sync_state",
        sa.Column("source_id", sa.Integer, sa.ForeignKey("sources.id"), primary_key=True),
        sa.Column("generation", sa.Integer, nullable=False),
        sa.Column("active_run_id", sa.Integer, sa.ForeignKey("collection_runs.id")),
        sa.Column("window_start", sa.DateTime(timezone=True)),
        sa.Column("window_end", sa.DateTime(timezone=True)),
        sa.Column("next_offset", sa.Integer, nullable=False),
        sa.Column("expected_total", sa.Integer),
        sa.Column("completed_through", sa.DateTime(timezone=True)),
        sa.Column("last_success_at", sa.DateTime(timezone=True)),
        sa.Column("retry_at", sa.DateTime(timezone=True)),
        sa.Column("error", sa.String(200)),
    )
    op.create_table(
        "advisory_sync_pages",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("source_id", sa.Integer, sa.ForeignKey("sources.id"), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("payload", sa.LargeBinary, nullable=False),
        sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
        sa.Column("start_offset", sa.Integer, nullable=False),
        sa.UniqueConstraint("source_id", "sha256", name="uq_advisory_sync_page_hash"),
        sa.UniqueConstraint("source_id", "id", name="uq_advisory_sync_page_source_id"),
    )
    op.create_table(
        "advisory_sync_revisions",
        sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("page_id", sa.Integer, nullable=False),
        sa.Column("source_id", sa.Integer, nullable=False),
        sa.Column("cve_id", sa.String(32), nullable=False),
        sa.Column("sha256", sa.String(64), nullable=False),
        sa.Column("entry_index", sa.Integer, nullable=False),
        sa.Column("published_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("modified_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("status", sa.String(80), nullable=False),
        sa.ForeignKeyConstraint(["source_id", "page_id"], ["advisory_sync_pages.source_id", "advisory_sync_pages.id"]),
        sa.UniqueConstraint("source_id", "cve_id", "sha256", name="uq_advisory_sync_revision_hash"),
    )
    op.create_index("ix_advisory_sync_revisions_page_id", "advisory_sync_revisions", ["page_id"])


def downgrade() -> None:
    op.drop_index("ix_advisory_sync_revisions_page_id", table_name="advisory_sync_revisions")
    op.drop_table("advisory_sync_revisions")
    op.drop_table("advisory_sync_pages")
    op.drop_table("advisory_sync_state")
