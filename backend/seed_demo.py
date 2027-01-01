"""Populate a migrated local database with a labelled offline investigation."""

import json
from uuid import UUID

import sqlalchemy as sa
from sqlalchemy.orm import Session

from app.core.config import settings
from app.db.session import SessionLocal
from app.models.investigations import investigations
from app.services.inventory import import_inventory
from app.services.investigations import (
    DEMO_DOMAIN,
    DEMO_OPERATOR,
    DEMO_REFERENCE,
    confirm_scope,
    create_draft,
    ingest_fixture,
    synthetic_demo_condition,
)


INVENTORY_ID = UUID("38b5348e-7f05-4a67-b6ed-fdf0c06dca41")
INVENTORY = json.dumps(
    {
        "observed_at": "2026-01-02T09:00:00Z",
        "software": [
            {
                "asset": "app.bayyinah-demo.test",
                "vendor": "Fictional Labs",
                "product": "Demo Portal",
                "version": "2.4.0",
            },
        ],
    },
    indent=2,
).encode("utf-8")


def seed_demo(db: Session, max_bytes: int) -> int:
    if len(INVENTORY) > max_bytes:
        raise ValueError("The demo inventory exceeds the configured evidence limit.")

    with db.begin():
        # Acquire the SQLite writer lock before looking up or creating the demo.
        db.execute(sa.update(investigations).where(sa.false()).values(status="draft"))
        investigation_id = db.scalar(sa.select(investigations.c.id).where(
            synthetic_demo_condition(),
        ).order_by(investigations.c.id).limit(1))
        if investigation_id is None:
            investigation_id = create_draft(db, DEMO_DOMAIN)
            confirm_scope(db, investigation_id, {
                "include_subdomains": True,
                "operator_label": DEMO_OPERATOR,
                "authorization_reference": DEMO_REFERENCE,
            })
        for key in ("demo-dns-first", "demo-dns-second"):
            ingest_fixture(db, investigation_id, key, max_bytes)

    import_inventory(db, investigation_id, INVENTORY_ID, INVENTORY)
    return investigation_id


def main() -> None:
    if settings.environment != "development":
        raise SystemExit("The demo seed command is available in local development only.")
    with SessionLocal() as db:
        investigation_id = seed_demo(db, settings.evidence_max_bytes)
    print(f"Synthetic demo: /workspace/?investigation={investigation_id}")


if __name__ == "__main__":
    main()
