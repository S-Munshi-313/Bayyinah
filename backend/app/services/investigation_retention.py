"""Remove one archived investigation and the data owned by it."""

from datetime import timedelta

import sqlalchemy as sa

from app.models.advisories import advisory_observations, investigation_advisory_runs
from app.models.domain_runs import domain_runs
from app.models.entities import CollectionRun
from app.models.inventory import inventory_import_requests, saved_assessments, software_inventory
from app.models.registration import registration_observations
from app.models.investigations import (
    deleted_investigation_ids, entities, evidence, finding_relationships, findings,
    investigations, observations, relationships, scopes,
)
from app.services.investigations import InvestigationError, get_investigation, lock_investigation, utc_now


def delete_archived(db, investigation_id, domain_confirmation):
    lock_investigation(db, investigation_id)
    investigation = get_investigation(db, investigation_id)
    if investigation["archived_at"] is None:
        raise InvestigationError(409, "Archive the investigation before deleting it.")
    if domain_confirmation != investigation["root_domain"]:
        raise InvestigationError(422, "Type the exact domain to confirm deletion.")

    run_ids = sa.union(
        sa.select(domain_runs.c.run_id).where(domain_runs.c.investigation_id == investigation_id),
        sa.select(investigation_advisory_runs.c.run_id).where(
            investigation_advisory_runs.c.investigation_id == investigation_id,
        ),
        sa.select(advisory_observations.c.collection_run_id).where(
            advisory_observations.c.investigation_id == investigation_id,
        ),
    )
    owned_runs = list(db.scalars(run_ids))
    # Both provider paths impose shorter deadlines than this grace period.
    running = db.scalar(sa.select(sa.exists().where(
        CollectionRun.id.in_(owned_runs),
        CollectionRun.status == "running",
        CollectionRun.started_at > utc_now() - timedelta(minutes=1),
    )))
    if running:
        raise InvestigationError(409, "Wait for the active collection run to finish before deleting.")

    for table in (
        finding_relationships, findings, relationships, observations, saved_assessments, software_inventory, inventory_import_requests,
        advisory_observations, investigation_advisory_runs, domain_runs, registration_observations,
        evidence, entities, scopes,
    ):
        db.execute(sa.delete(table).where(table.c.investigation_id == investigation_id))
    if owned_runs:
        db.execute(sa.delete(CollectionRun).where(CollectionRun.id.in_(owned_runs)))

    db.execute(sa.insert(deleted_investigation_ids).values(id=investigation_id))
    db.execute(sa.delete(investigations).where(investigations.c.id == investigation_id))
