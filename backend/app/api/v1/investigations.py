"""Local investigation API for fixture, public advisory, and inventory evidence."""

from base64 import b64encode
import json
from datetime import datetime, timezone
from ipaddress import ip_address
from sqlite3 import OperationalError as SQLiteOperationalError
from typing import Annotated, Literal
from uuid import UUID

import sqlalchemy as sa
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response
from fastapi.concurrency import run_in_threadpool
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator
from sqlalchemy.exc import IntegrityError, OperationalError
from sqlalchemy.orm import Session

from app.connectors.nvd import NVDConnector
from app.core.config import settings
from app.db.session import get_db
from app.models.advisories import advisory_observations
from app.models.investigations import (
    entities, evidence, finding_relationships, findings, investigations,
    observations, relationships,
)
from app.models.inventory import saved_assessments, software_inventory
from app.models.registration import registration_observations
from app.services import advisories, applicability, domain_collection, inventory, investigation_retention
from app.services import certificates, http_headers, network_evidence, registration, registration_history
from app.connectors.google_dns import GoogleDNSConnector
from app.services import investigations as service


def require_direct_loopback(request: Request):
    if settings.environment not in {"development", "test", "local"}:
        raise HTTPException(404, "Investigation API is available in local development only.")

    try:
        client_is_local = request.client is not None and ip_address(request.client.host).is_loopback
        host = request.url.hostname
        host_is_local = host == "localhost" or ip_address(host or "").is_loopback
    except ValueError:
        client_is_local = host_is_local = False

    forwarded = "forwarded" in request.headers or any(
        name.startswith("x-forwarded-") for name in request.headers
    )
    if not client_is_local or not host_is_local or forwarded or len(request.headers.getlist('host')) != 1:
        raise HTTPException(403, "Investigation API requires a direct local client.")


def require_local_development(request: Request):
    require_direct_loopback(request)
    if "origin" in request.headers:
        raise HTTPException(403, "Investigation API requires a direct local client.")


def require_local_setup(request: Request):
    require_direct_loopback(request)
    origins = request.headers.getlist("origin")
    fetch_sites = request.headers.getlist("sec-fetch-site")
    # A CLI client need not supply browser headers. A browser write must
    # identify the exact origin of this direct loopback request.
    if not origins and not fetch_sites:
        return
    url = request.url
    hostname = url.hostname
    authority = f"[{hostname}]" if ":" in hostname else hostname
    try:
        port = url.port
    except ValueError as exc:
        raise HTTPException(403, "Setup requires the same local origin.") from exc
    if port is not None and port != {"http": 80, "https": 443}.get(url.scheme):
        authority = f"{authority}:{port}"
    if origins != [f"{url.scheme}://{authority}"] or fetch_sites not in ([], ["same-origin"]):
        raise HTTPException(403, "Setup requires the same local origin.")
    if request.method in {"POST", "PATCH"}:
        media_type = request.headers.get("content-type", "").partition(";")[0].strip().lower()
        if media_type != "application/json":
            raise HTTPException(415, "Send setup data as application/json.")


router = APIRouter(
    prefix="/investigations", tags=["Investigations"],
    dependencies=[Depends(require_local_development)],
)

setup_router = APIRouter(
    prefix="/investigations", tags=["Investigations"],
    dependencies=[Depends(require_local_setup)],
)

Database = Annotated[Session, Depends(get_db)]
Offset = Annotated[int, Query(ge=0)]
Limit = Annotated[int, Query(ge=1, le=100)]


class CreateInvestigation(BaseModel):
    model_config = ConfigDict(extra="forbid")
    domain: Annotated[str, StringConstraints(min_length=1, max_length=254)]

    @field_validator("domain")
    @classmethod
    def normalize_domain(cls, value: str) -> str:
        return service.canonical_domain(value)


class ConfirmScope(BaseModel):
    model_config = ConfigDict(extra="forbid")
    include_subdomains: bool
    operator_label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
    authorization_reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class StartDomainCollection(BaseModel):
    model_config = ConfigDict(extra="forbid")
    request_id: UUID


class ConfirmPermanentDeletion(BaseModel):
    model_config = ConfigDict(extra="forbid")
    domain: str = Field(min_length=1, max_length=253)


class ArchiveInvestigation(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    archived: bool


class IngestFixture(BaseModel):
    model_config = ConfigDict(extra="forbid")
    fixture_key: str = Field(min_length=1, max_length=100)


class AttachNVDAdvisory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    source_id: int = Field(gt=0)
    cve_id: str = Field(pattern=r"^CVE-[0-9]{4}-[0-9]{4,24}$", max_length=32)
    request_id: UUID


def response_row(row):
    return {
        key: value.replace(tzinfo=timezone.utc) if isinstance(value, datetime) else value
        for key, value in row.items()
    }


def investigation_or_404(db, investigation_id):
    try:
        return service.get_investigation(db, investigation_id)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@setup_router.post("/", status_code=201)
def create_investigation(body: CreateInvestigation, db: Database):
    with db.begin():
        investigation_id = service.create_draft(db, body.domain)
        result = response_row(service.get_investigation(db, investigation_id))
    return result


@setup_router.delete("/{investigation_id}", status_code=204)
def delete_investigation_draft(
    investigation_id: int, db: Database, if_match: Annotated[str, Header()],
):
    try:
        with db.begin():
            service.delete_draft(db, investigation_id, if_match)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(409, "This investigation has linked records and cannot be deleted.") from exc


@setup_router.post("/{investigation_id}/permanent-deletion", status_code=204)
def permanently_delete_investigation(investigation_id: int, body: ConfirmPermanentDeletion, db: Database):
    try:
        with db.begin():
            investigation_retention.delete_archived(db, investigation_id, body.domain)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    except IntegrityError as exc:
        raise HTTPException(409, "The investigation still has linked records. Nothing was deleted.") from exc


@setup_router.patch("/{investigation_id}/archive", status_code=204)
def set_investigation_archive(investigation_id: int, body: ArchiveInvestigation, db: Database):
    try:
        with db.begin():
            service.set_archive_status(db, investigation_id, body.archived)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/")
def list_investigations(db: Database, skip: Offset = 0, limit: Limit = 20, archived: bool = False):
    archive_filter = investigations.c.archived_at.is_not(None) if archived else investigations.c.archived_at.is_(None)
    try:
        total = db.scalar(sa.select(sa.func.count()).select_from(investigations).where(archive_filter))
        rows = db.execute(sa.select(
            investigations, service.synthetic_demo_condition().label("is_synthetic_demo"),
        ).where(archive_filter).order_by(
            investigations.c.created_at.desc(), investigations.c.id.desc(),
        ).offset(skip).limit(limit)).mappings()
    except OperationalError as exc:
        if isinstance(exc.orig, SQLiteOperationalError) and str(exc.orig).startswith(("no such table:", "no such column:")):
            raise HTTPException(
                503, {"code": "database_upgrade_required"},
            ) from exc
        raise
    return {"total": total, "skip": skip, "limit": limit, "items": [response_row(row) for row in rows]}


@router.get("/{investigation_id}")
def read_investigation(investigation_id: int, db: Database):
    investigation = response_row(investigation_or_404(db, investigation_id))
    scope = service.get_scope(db, investigation_id)
    investigation["is_synthetic_demo"] = (
        investigation["root_domain"] == service.DEMO_DOMAIN
        and scope is not None
        and scope["operator_label"] == service.DEMO_OPERATOR
        and scope["authorization_reference"] == service.DEMO_REFERENCE
    )
    investigation["scope"] = (
        None if scope is None else {
            **response_row(scope),
            "authorized_domain": investigation["root_domain"],
            "authorization_status": "self_attested",
        }
    )
    return investigation


@setup_router.post("/{investigation_id}/scope-confirmation")
def confirm_scope(investigation_id: int, body: ConfirmScope, db: Database):
    try:
        with db.begin():
            scope = response_row(service.confirm_scope(db, investigation_id, body.model_dump()))
            domain = service.get_investigation(db, investigation_id)["root_domain"]
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return {**scope, "authorized_domain": domain, "authorization_status": "self_attested"}


@router.post("/{investigation_id}/fixture-ingestions")
def ingest_fixture(investigation_id: int, body: IngestFixture, db: Database):
    if not settings.fixture_ingestion_enabled:
        raise HTTPException(404, "Fixture ingestion is disabled.")
    try:
        with db.begin():
            return service.ingest_fixture(db, investigation_id, body.fixture_key, settings.evidence_max_bytes)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


def list_rows(db, table, investigation_id, columns, sort_column, skip, limit):
    investigation_or_404(db, investigation_id)
    condition = table.c.investigation_id == investigation_id
    total = db.scalar(sa.select(sa.func.count()).select_from(table).where(condition))
    rows = db.execute(sa.select(*columns).where(condition)
                      .order_by(sort_column.desc(), table.c.id.desc()).offset(skip).limit(limit)).mappings()
    return {"total": total, "skip": skip, "limit": limit, "items": [response_row(row) for row in rows]}


@router.get("/{investigation_id}/evidence/")
def list_evidence(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    columns = [column for column in evidence.c if column is not evidence.c.payload_bytes]
    return list_rows(db, evidence, investigation_id, columns, evidence.c.ingested_at, skip, limit)


def scoped_detail(db, table, investigation_id, row_id):
    row = db.execute(sa.select(table).where(
        table.c.investigation_id == investigation_id, table.c.id == row_id,
    )).mappings().one_or_none()
    if row is None:
        raise HTTPException(404, "Investigation record not found.")
    return response_row(row)


def domain_records_adapter(source: Literal["dns", "rdap", "certificates", "subdomains"] = "dns"):
    try:
        return domain_collection.configured_connector(source)()
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/{investigation_id}/domain-collection")
def domain_collection_status(
    investigation_id: int, db: Database, response: Response, source: Literal["dns", "rdap", "certificates", "subdomains"] = "dns",
):
    try:
        result = domain_collection.describe_collection(db, investigation_id, source)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    response.headers["Cache-Control"] = "no-store"
    if result["latest_run"] is not None:
        result["latest_run"] = response_row(result["latest_run"])
    return result


@setup_router.post("/{investigation_id}/domain-collection")
async def run_domain_collection(
    investigation_id: int, body: StartDomainCollection, db: Database,
    source: Literal["dns", "rdap", "certificates", "subdomains"] = "dns", adapter=Depends(domain_records_adapter),
    record_type: Literal["NS", "A", "AAAA", "MX", "CNAME"] = "NS",
):
    if source == "dns" and isinstance(adapter, GoogleDNSConnector):
        adapter.record_type = record_type
    elif record_type != "NS":
        raise HTTPException(422, "This source does not support the selected DNS record type.")
    try:
        result = await domain_collection.start_domain_collection(
            db, investigation_id, str(body.request_id), adapter, source,
        )
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return response_row(result)


@router.get("/{investigation_id}/evidence/{evidence_id}")
def read_evidence(investigation_id: int, evidence_id: int, db: Database):
    result = scoped_detail(db, evidence, investigation_id, evidence_id)
    result["payload_base64"] = b64encode(result.pop("payload_bytes")).decode("ascii")
    if result["source_kind"] == domain_collection.SOURCE_TYPE:
        collection = domain_collection.evidence_collection_detail(db, evidence_id)
        if collection is not None:
            result["collection"] = dict(collection)
    return result


@router.get("/{investigation_id}/observations/")
def list_observations(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    columns = (
        *observations.c,
        sa.select(entities.c.canonical_value).where(
            entities.c.id == observations.c.subject_entity_id,
        ).scalar_subquery().label("subject"),
        sa.select(entities.c.canonical_value).where(
            entities.c.id == observations.c.object_entity_id,
        ).scalar_subquery().label("object"),
    )
    return list_rows(db, observations, investigation_id, columns, observations.c.observed_at, skip, limit)


@setup_router.post("/{investigation_id}/registrations/import")
async def import_registration(investigation_id: int, request: Request, db: Database):
    if request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Send an application/json registration extract.")
    if request.headers.get("content-encoding", "identity").strip().lower() != "identity":
        raise HTTPException(415, "Send an uncompressed JSON extract.")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > min(settings.evidence_max_bytes, 16 * 1024):
            raise HTTPException(413, "Registration extract exceeds the upload limit.")
        payload.extend(chunk)
    try:
        return await run_in_threadpool(registration.import_extract, db, investigation_id, bytes(payload))
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@setup_router.post("/{investigation_id}/certificates")
async def import_certificate(investigation_id: int, request: Request, db: Database,
                             source: Annotated[str, Query(pattern=r"^[\w .,&'()+/-]{1,100}$")]):
    if not source.strip():
        raise HTTPException(422, "Enter a source label.")
    if (request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json"
            or request.headers.get("content-encoding", "identity").strip().lower() != "identity"):
        raise HTTPException(415, "Send an uncompressed JSON certificate upload.")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > min(settings.evidence_max_bytes, certificates.MAX_PEM_BYTES * 2):
            raise HTTPException(413, "Certificate upload exceeds the evidence limit.")
        payload.extend(chunk)
    try:
        body = json.loads(payload, object_pairs_hook=inventory.unique_object)
        if not isinstance(body, dict) or set(body) != {"pem"} or not isinstance(body["pem"], str):
            raise ValueError
        pem = body["pem"].encode("ascii")
    except (ValueError, RecursionError) as exc:
        raise HTTPException(422, "Provide one public PEM certificate.") from exc
    if len(pem) > min(settings.evidence_max_bytes, certificates.MAX_PEM_BYTES):
        raise HTTPException(413, "Certificate exceeds the evidence limit.")
    try:
        return await run_in_threadpool(certificates.save, db, investigation_id, pem, source.strip())
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@setup_router.post("/{investigation_id}/network-evidence/collect")
def collect_network_evidence(investigation_id: int, db: Database):
    try:
        return network_evidence.collect(db, investigation_id)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/{investigation_id}/network-evidence")
def list_network_evidence(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    investigation_or_404(db, investigation_id)
    condition = sa.and_(evidence.c.investigation_id == investigation_id, evidence.c.source_kind == network_evidence.SOURCE)
    total = db.scalar(sa.select(sa.func.count()).select_from(evidence).where(condition))
    rows = db.execute(sa.select(evidence).where(condition).order_by(
        evidence.c.source_event_at.desc(), evidence.c.id.desc(),
    ).offset(skip).limit(limit)).mappings()
    return {"total": total, "skip": skip, "limit": limit,
            "items": [response_row(network_evidence.describe(row)) for row in rows]}


@setup_router.post("/{investigation_id}/http-headers/collect")
async def collect_http_headers(investigation_id: int, db: Database):
    try:
        return await http_headers.capture(db, investigation_id)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@setup_router.post("/{investigation_id}/http-headers")
async def import_http_headers(investigation_id: int, request: Request, db: Database):
    if (request.headers.get("content-type", "").partition(";")[0].strip().lower() != "application/json"
            or request.headers.get("content-encoding", "identity").strip().lower() != "identity"):
        raise HTTPException(415, "Send an uncompressed JSON response extract.")
    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > min(settings.evidence_max_bytes, 32 * 1024):
            raise HTTPException(413, "Response extract exceeds the evidence limit.")
        payload.extend(chunk)
    try:
        return await run_in_threadpool(http_headers.save, db, investigation_id, bytes(payload))
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/{investigation_id}/http-headers")
def list_http_headers(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    investigation_or_404(db, investigation_id)
    condition = sa.and_(evidence.c.investigation_id == investigation_id, evidence.c.source_kind == http_headers.SOURCE)
    total = db.scalar(sa.select(sa.func.count()).select_from(evidence).where(condition))
    rows = db.execute(sa.select(evidence).where(condition).order_by(
        evidence.c.source_event_at.desc(), evidence.c.id.desc(),
    ).offset(skip).limit(limit)).mappings()
    return {"total": total, "skip": skip, "limit": limit, "items": [response_row(http_headers.describe(row)) for row in rows]}


@router.get("/{investigation_id}/certificates")
def list_certificates(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    investigation_or_404(db, investigation_id)
    return certificates.list_saved(db, investigation_id, skip, limit)


@router.get("/{investigation_id}/registrations/")
def list_registrations(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    return list_rows(
        db, registration_observations, investigation_id, registration_observations.c,
        registration_observations.c.observed_at, skip, limit,
    )


@router.get("/{investigation_id}/findings/")
def list_findings(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    return list_rows(db, findings, investigation_id, findings.c, findings.c.created_at, skip, limit)


def finding_support(db, investigation_id, finding_ids):
    if not finding_ids:
        return {}

    by_finding = {finding_id: [] for finding_id in finding_ids}
    subject = entities.alias("subject")
    object_entity = entities.alias("object_entity")
    support = db.execute(
        sa.select(
            finding_relationships.c.finding_id,
            relationships.c.id.label("relationship_id"), relationships.c.relationship_type,
            relationships.c.rule_version.label("relationship_rule_version"),
            observations.c.id.label("observation_id"), observations.c.evidence_id,
            observations.c.evidence_locator, observations.c.extractor_version, observations.c.observed_at,
            subject.c.id.label("subject_id"), subject.c.canonical_value.label("subject"),
            object_entity.c.id.label("object_id"), object_entity.c.canonical_value.label("object"),
        )
        .join_from(finding_relationships, relationships, finding_relationships.c.relationship_id == relationships.c.id)
        .join(observations, relationships.c.source_observation_id == observations.c.id)
        .join(subject, observations.c.subject_entity_id == subject.c.id)
        .join(object_entity, observations.c.object_entity_id == object_entity.c.id)
        .where(finding_relationships.c.investigation_id == investigation_id,
               finding_relationships.c.finding_id.in_(finding_ids))
        .order_by(observations.c.observed_at, relationships.c.id)
    ).mappings()
    for row in support:
        item = response_row(row)
        by_finding[item.pop("finding_id")].append(item)
    return by_finding


@router.get("/{investigation_id}/findings/{finding_id}")
def read_finding(investigation_id: int, finding_id: int, db: Database):
    result = scoped_detail(db, findings, investigation_id, finding_id)
    result["support"] = finding_support(db, investigation_id, [finding_id])[finding_id]
    return result


def get_nvd_connector() -> NVDConnector:
    return NVDConnector()


@router.post("/{investigation_id}/nvd-advisories")
async def attach_nvd_advisory(
    investigation_id: int, body: AttachNVDAdvisory, db: Database,
    connector: Annotated[NVDConnector, Depends(get_nvd_connector)],
):
    if not settings.nvd_advisory_collection_enabled:
        raise HTTPException(404, "NVD advisory collection is disabled.")
    try:
        result = await advisories.attach_nvd_advisory(
            db, investigation_id, body.source_id, body.cve_id, body.request_id,
            settings.evidence_max_bytes, connector,
        )
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc
    return response_row(result)


@router.get("/{investigation_id}/nvd-advisories")
def list_nvd_advisories(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    investigation_or_404(db, investigation_id)
    condition = advisory_observations.c.investigation_id == investigation_id
    total = db.scalar(sa.select(sa.func.count()).select_from(advisory_observations).where(condition))
    rows = db.execute(advisories.advisory_query().where(condition).order_by(
        evidence.c.ingested_at.desc(), advisory_observations.c.evidence_id.desc(),
    ).offset(skip).limit(limit)).mappings()
    return {"total": total, "skip": skip, "limit": limit, "items": [response_row(row) for row in rows]}


@setup_router.post("/{investigation_id}/software-inventory")
async def import_software_inventory(
    investigation_id: int, request: Request, db: Database,
    request_id: Annotated[UUID, Header(alias="Idempotency-Key")],
):
    media_type = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    encoding = request.headers.get("content-encoding", "identity").strip().lower()
    if media_type != "application/json" or encoding != "identity":
        raise HTTPException(415, "Send an uncompressed application/json inventory.")

    payload = bytearray()
    async for chunk in request.stream():
        if len(payload) + len(chunk) > settings.evidence_max_bytes:
            raise HTTPException(413, "Inventory exceeds the configured evidence limit.")
        payload.extend(chunk)

    try:
        return await run_in_threadpool(
            inventory.import_inventory, db, investigation_id, request_id, bytes(payload),
        )
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/{investigation_id}/software-inventory")
def list_software_inventory(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    investigation_or_404(db, investigation_id)
    condition = software_inventory.c.investigation_id == investigation_id
    total = db.scalar(sa.select(sa.func.count()).select_from(software_inventory).where(condition))
    rows = db.execute(
        sa.select(
            *software_inventory.c,
            entities.c.canonical_value.label("asset"),
            evidence.c.source_event_at.label("observed_at"),
            evidence.c.ingested_at.label("imported_at"),
        )
        .join_from(software_inventory, entities, software_inventory.c.asset_entity_id == entities.c.id)
        .join_from(software_inventory, evidence, software_inventory.c.evidence_id == evidence.c.id)
        .where(condition)
        .order_by(software_inventory.c.id.desc())
        .offset(skip)
        .limit(limit)
    ).mappings()
    items = [
        {
            **response_row(row), "evidence_locator": f"/software/{row['item_index']}",
            "normalized_product": inventory.normalize_product(row["product"]),
            "normalized_version": inventory.normalize_version(row["version"]),
        }
        for row in rows
    ]
    return {"total": total, "skip": skip, "limit": limit, "items": items}


class ApplicabilityRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    inventory_id: int = Field(gt=0, le=2_147_483_647)
    revision_id: int = Field(gt=0, le=2_147_483_647)
    part: Literal["a", "o", "h"]
    vendor: str = Field(pattern="^" + applicability.TOKEN.pattern + "$")
    product: str = Field(pattern="^" + applicability.TOKEN.pattern + "$")
    identity_confirmed: Literal[True]


@setup_router.post("/{investigation_id}/software-applicability")
def assess_software(investigation_id: int, body: ApplicabilityRequest, db: Database):
    try:
        return applicability.assess(
            db, investigation_id, body.inventory_id, body.revision_id, (body.part, body.vendor, body.product),
        )
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@setup_router.post("/{investigation_id}/software-assessments")
def save_assessment(investigation_id: int, body: ApplicabilityRequest, db: Database, response: Response):
    try:
        row, created = applicability.save(
            db, investigation_id, body.inventory_id, body.revision_id, (body.part, body.vendor, body.product),
        )
        response.status_code = 201 if created else 200
        return response_row(row)
    except service.InvestigationError as exc:
        raise HTTPException(exc.status_code, str(exc)) from exc


@router.get("/{investigation_id}/software-assessments")
def list_software_assessments(investigation_id: int, db: Database, skip: Offset = 0, limit: Limit = 20):
    investigation_or_404(db, investigation_id)
    condition = saved_assessments.c.investigation_id == investigation_id
    total = db.scalar(sa.select(sa.func.count()).select_from(saved_assessments).where(condition))
    rows = db.execute(sa.select(saved_assessments).where(condition).order_by(
        saved_assessments.c.id.desc(),
    ).offset(skip).limit(limit)).mappings()
    return {"total": total, "skip": skip, "limit": limit, "items": [response_row(row) for row in rows]}


@router.get("/{investigation_id}/report")
def read_report(
    investigation_id: int, request: Request, response: Response, db: Database,
    section_limit: Limit = 20, download: bool = False,
):
    connection = db.connection()
    if connection.dialect.name == "sqlite" and not connection.connection.driver_connection.in_transaction:
        # SQLite's legacy driver mode does not start a transaction on SELECT.
        # Use a read snapshot so counts and evidence links agree across sections.
        connection.exec_driver_sql("BEGIN")

    investigation = read_investigation(investigation_id, db)
    archive_filter = (
        investigations.c.archived_at.is_(None)
        if investigation["archived_at"] is None
        else investigations.c.archived_at.is_not(None)
    )
    investigation["display_number"] = db.scalar(
        sa.select(sa.func.count()).select_from(investigations).where(
            archive_filter, investigations.c.id <= investigation_id,
        )
    )
    scope = investigation["scope"]
    if scope is not None:
        investigation["scope"] = {
            field: scope[field] for field in (
                "authorized_domain", "include_subdomains", "confirmed_at", "authorization_status",
            )
        }

    def link(route: str, **params: int) -> str:
        return request.url_for(route, investigation_id=investigation_id, **params).path

    sections = {}
    for name, read_section in (
        ("evidence", list_evidence),
        ("observations", list_observations),
        ("registrations", list_registrations),
        ("certificates", list_certificates),
        ("http_headers", list_http_headers),
        ("network_evidence", list_network_evidence),
        ("software_inventory", list_software_inventory),
        ("software_assessments", list_software_assessments),
        ("advisories", list_nvd_advisories),
        ("findings", list_findings),
    ):
        section = read_section(investigation_id, db, skip=0, limit=section_limit)
        section["href"] = link(read_section.__name__)
        section["truncated"] = section["total"] > len(section["items"])
        sections[name] = section

    for item in sections["evidence"]["items"]:
        item["href"] = link("read_evidence", evidence_id=item["id"])
    for name in ("observations", "registrations", "certificates", "http_headers", "network_evidence", "software_inventory", "advisories"):
        for item in sections[name]["items"]:
            item["evidence_href"] = link("read_evidence", evidence_id=item["evidence_id"])
    for item in sections["software_assessments"]["items"]:
        result = item["result"]
        item["inventory_href"] = link("read_evidence", evidence_id=result["inventory"]["evidence_id"])
        item["advisory_href"] = request.url_for("download_page", page_id=result["advisory"]["page_id"]).path

    finding_items = sections["findings"]["items"]
    support_by_id = finding_support(db, investigation_id, [item["id"] for item in finding_items])
    unsupported_count = 0
    for item in finding_items:
        item["href"] = link("read_finding", finding_id=item["id"])
        item["support"] = support_by_id[item["id"]]
        if not item["support"]:
            unsupported_count += 1
        for support in item["support"]:
            support["evidence_href"] = link("read_evidence", evidence_id=support["evidence_id"])

    latest_domain_run = domain_collection.run_summary(db, investigation_id)
    comparison = domain_collection.compare_nameserver_snapshots(db, investigation_id)
    if comparison is not None:
        for snapshot in ("previous", "current"):
            comparison[snapshot] = response_row(comparison[snapshot])
    registration_comparison = registration_history.compare_snapshots(db, investigation_id, investigation["root_domain"])
    for side in ("previous", "current"):
        snapshot = registration_comparison[side]
        if snapshot is not None:
            registration_comparison[side] = response_row(snapshot)
            registration_comparison[side]["evidence_href"] = link("read_evidence", evidence_id=snapshot["evidence_id"])
    response.headers["Cache-Control"] = "no-store"
    if download:
        response.headers["Content-Disposition"] = f'attachment; filename="investigation-{investigation_id}.json"'
    return {
        "schema_version": 1,
        "http_headers_unavailable_reason": http_headers.availability(
            investigation, service.get_scope(db, investigation_id),
        ),
        "network_evidence_unavailable_reason": network_evidence.availability(
            investigation, service.get_scope(db, investigation_id),
        ),
        "public_certificates": certificates.latest_public(db, investigation_id, investigation["root_domain"]),
        "public_subdomains": certificates.latest_subdomains(db, investigation_id, investigation["root_domain"]),
        "generated_at": service.utc_now().replace(tzinfo=timezone.utc),
        "investigation": investigation,
        "latest_domain_run": response_row(latest_domain_run) if latest_domain_run else None,
        "nameserver_comparison": comparison,
        "registration_comparison": registration_comparison,
        "dns_records": domain_collection.dns_summary(db, investigation_id, investigation["root_domain"]),
        "registration_summary": registration.summary(db, investigation_id, investigation["root_domain"],
                                                     service.utc_now().replace(tzinfo=timezone.utc)),
        "coverage": {
            "scope_confirmed": scope is not None,
            "has_evidence": sections["evidence"]["total"] > 0,
            "sections_truncated": any(section["truncated"] for section in sections.values()),
            "unsupported_findings_included": unsupported_count,
        },
        "sections": sections,
    }
