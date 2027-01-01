
from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def utc_now():
    return datetime.now(timezone.utc)


class Connector(Base):
    __tablename__ = "connectors"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    sources: Mapped[list["Source"]] = relationship(
        back_populates="connector"
    )


class Source(Base):
    __tablename__ = "sources"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name: Mapped[str] = mapped_column(String(150), nullable=False)
    source_type: Mapped[str] = mapped_column(String(50), nullable=False)
    base_url: Mapped[str | None] = mapped_column(String(500), nullable=True)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    connector_id: Mapped[int | None] = mapped_column(
        ForeignKey("connectors.id"), nullable=True
    )

    connector: Mapped["Connector | None"] = relationship(
        back_populates="sources"
    )

    collection_runs: Mapped[list["CollectionRun"]] = relationship(
        back_populates="source"
    )

    intelligence_items: Mapped[list["IntelligenceItem"]] = relationship(
        back_populates="source"
    )


class CollectionRun(Base):
    __tablename__ = "collection_runs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id"), nullable=False
    )

    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )

    started_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    finished_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    records_collected: Mapped[int] = mapped_column(
        Integer, default=0, nullable=False
    )

    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)

    source: Mapped["Source"] = relationship(
        back_populates="collection_runs"
    )


class IntelligenceItem(Base):
    __tablename__ = "intelligence_items"

    __table_args__ = (
        UniqueConstraint(
            "source_id",
            "external_id",
            name="uq_intelligence_source_external_id",
        ),
        Index("ix_intelligence_title", "title"),
        Index("ix_intelligence_collected_at", "collected_at"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)

    source_id: Mapped[int] = mapped_column(
        ForeignKey("sources.id"), nullable=False
    )

    external_id: Mapped[str | None] = mapped_column(
        String(200), nullable=True
    )

    title: Mapped[str] = mapped_column(String(500), nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)

    source_url: Mapped[str | None] = mapped_column(
        String(1000), nullable=True
    )

    content_type: Mapped[str] = mapped_column(
        String(50), default="general", nullable=False
    )

    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True
    )

    collected_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=utc_now
    )

    verification_status: Mapped[str] = mapped_column(
        String(30), default="unverified", nullable=False
    )

    tags: Mapped[list[str]] = mapped_column(
        JSON, default=list, nullable=False
    )

    source: Mapped["Source"] = relationship(
        back_populates="intelligence_items"
    )
