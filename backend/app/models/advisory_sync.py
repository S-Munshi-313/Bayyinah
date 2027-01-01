"""Source checkpoints, original NVD pages and distinct advisory revisions."""

import sqlalchemy as sa

from app.db.base import Base


sync_state = sa.Table(
    "advisory_sync_state", Base.metadata,
    sa.Column("source_id", sa.ForeignKey("sources.id"), primary_key=True),
    sa.Column("generation", sa.Integer, nullable=False),
    sa.Column("active_run_id", sa.ForeignKey("collection_runs.id")),
    sa.Column("window_start", sa.DateTime(timezone=True)),
    sa.Column("window_end", sa.DateTime(timezone=True)),
    sa.Column("next_offset", sa.Integer, nullable=False),
    sa.Column("expected_total", sa.Integer),
    sa.Column("completed_through", sa.DateTime(timezone=True)),
    sa.Column("last_success_at", sa.DateTime(timezone=True)),
    sa.Column("retry_at", sa.DateTime(timezone=True)),
    sa.Column("error", sa.String(200)),
)

sync_pages = sa.Table(
    "advisory_sync_pages", Base.metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("source_id", sa.ForeignKey("sources.id"), nullable=False),
    sa.Column("sha256", sa.String(64), nullable=False),
    sa.Column("payload", sa.LargeBinary, nullable=False),
    sa.Column("retrieved_at", sa.DateTime(timezone=True), nullable=False),
    sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
    sa.Column("window_end", sa.DateTime(timezone=True), nullable=False),
    sa.Column("start_offset", sa.Integer, nullable=False),
    sa.UniqueConstraint("source_id", "sha256", name="uq_advisory_sync_page_hash"),
    sa.UniqueConstraint("source_id", "id", name="uq_advisory_sync_page_source_id"),
)

advisory_revisions = sa.Table(
    "advisory_sync_revisions", Base.metadata,
    sa.Column("id", sa.Integer, primary_key=True),
    sa.Column("page_id", sa.Integer, nullable=False, index=True),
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
