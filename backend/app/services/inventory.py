"""Import an operator-supplied inventory without contacting its assets."""

import json
from datetime import datetime, timezone
from hashlib import sha256
from typing import Annotated
from unicodedata import category, normalize
from uuid import UUID

import sqlalchemy as sa
from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, StringConstraints, ValidationError, field_validator
from sqlalchemy.orm import Session

from app.models.investigations import evidence
from app.models.inventory import inventory_import_requests, software_inventory
from app.services.investigations import (
    InvestigationError, canonical_domain, domain_in_scope, get_investigation,
    get_or_create_entity, get_scope, insert_row, lock_investigation, utc_now,
)

SOURCE_KIND = "operator_software_inventory"
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class SoftwareEntry(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    asset: Annotated[str, StringConstraints(min_length=1, max_length=254)]
    vendor: ShortText | None = None
    product: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=150)]
    version: ShortText | None = None

    @field_validator("vendor", "product", "version", mode="before")
    @classmethod
    def check_printable(cls, value):
        if isinstance(value, str) and any(category(char) in {"Cc", "Cf", "Cs"} for char in value):
            raise ValueError("Inventory text must be printable.")
        return value

    @field_validator("asset")
    @classmethod
    def normalize_asset(cls, value: str) -> str:
        return canonical_domain(value)


class SoftwareInventory(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    observed_at: AwareDatetime
    software: Annotated[list[SoftwareEntry], Field(min_length=1, max_length=1000)]


    @field_validator("observed_at", mode="before")
    @classmethod
    def parse_timestamp(cls, value):
        if not isinstance(value, str):
            raise ValueError("Expected an ISO timestamp with an offset.")
        return datetime.fromisoformat(value)


def unique_object(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError("JSON object contains a repeated key.")
    return fields


def normalize_product(value: str) -> str:
    return " ".join(normalize("NFKC", value).casefold().split())


def normalize_version(value: str | None) -> str | None:
    return normalize("NFC", value.strip()) if value is not None else None


def import_inventory(db: Session, investigation_id: int, request_id: UUID, payload: bytes):
    try:
        fields = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_object)
        document = SoftwareInventory.model_validate(fields)
        observed_at = document.observed_at.astimezone(timezone.utc).replace(tzinfo=None)
    except ValidationError as exc:
        issue = exc.errors(include_input=False, include_context=False, include_url=False)[0]
        location = "/".join(str(part) for part in issue["loc"]
                            if isinstance(part, int) or part in {"observed_at", "software", "asset", "vendor", "product", "version"})
        message = f"Invalid inventory field at /{location}." if location else "Invalid inventory document structure."
        raise InvestigationError(422, message) from exc
    except (ValueError, OverflowError, RecursionError) as exc:
        raise InvestigationError(422, "Invalid inventory document.") from exc

    request_key = str(request_id)
    digest = sha256(payload).hexdigest()
    with db.begin():
        lock_investigation(db, investigation_id)
        investigation = get_investigation(db, investigation_id)
        scope = get_scope(db, investigation_id)
        if scope is None or investigation["archived_at"] is not None:
            raise InvestigationError(409, "An active investigation with confirmed scope is required.")

        source_filter = (
            evidence.c.investigation_id == investigation_id,
            evidence.c.source_kind == SOURCE_KIND,
        )
        previous = db.execute(sa.select(evidence).where(
            *source_filter,
            sa.or_(
                evidence.c.source_event_key == request_key,
                evidence.c.id == sa.select(inventory_import_requests.c.evidence_id).where(
                    inventory_import_requests.c.investigation_id == investigation_id,
                    inventory_import_requests.c.request_id == request_key,
                ).scalar_subquery(),
            ),
        ).limit(1)).mappings().one_or_none()
        if previous is not None and previous["payload_sha256"] != digest:
            raise InvestigationError(409, "Request ID already belongs to a different inventory document.")
        if previous is None:
            previous = db.execute(sa.select(evidence).where(
                *source_filter, evidence.c.payload_sha256 == digest,
            ).order_by(evidence.c.id).limit(1)).mappings().one_or_none()
            if previous is not None:
                db.execute(sa.insert(inventory_import_requests).values(
                    investigation_id=investigation_id, request_id=request_key, evidence_id=previous["id"],
                ))

        if previous is not None:
            if previous["payload_bytes"] != payload:
                raise InvestigationError(409, "Saved inventory failed its integrity check.")
            count = db.scalar(sa.select(sa.func.count()).select_from(software_inventory).where(
                software_inventory.c.evidence_id == previous["id"],
            ))
            return inventory_summary(previous["id"], count, digest, len(document.software),
                                     duplicate=previous["source_event_key"] != request_key)

        entries = {}
        for index, item in enumerate(document.software):
            if not domain_in_scope(item.asset, investigation["root_domain"], scope["include_subdomains"]):
                raise InvestigationError(422, f"Asset at /software/{index}/asset is outside the confirmed scope.")
            key = (item.asset, normalize_product(item.vendor) if item.vendor else None,
                   normalize_product(item.product), normalize_version(item.version))
            entries.setdefault(key, (index, item))

        evidence_id = insert_row(
            db, evidence, investigation_id=investigation_id, scope_id=scope["id"],
            source_kind=SOURCE_KIND, source_label="Operator-supplied software inventory",
            source_event_key=request_key, media_type="application/json",
            payload_bytes=payload, payload_sha256=digest, ingested_at=utc_now(),
            source_event_at=observed_at,
        )
        asset_ids = {
            asset: get_or_create_entity(db, investigation_id, "domain", asset)
            for asset in dict.fromkeys(item.asset for _, item in entries.values())
        }
        db.execute(sa.insert(software_inventory), [
            {
                "investigation_id": investigation_id,
                "evidence_id": evidence_id,
                "asset_entity_id": asset_ids[item.asset],
                "item_index": index,
                "vendor": item.vendor,
                "product": item.product,
                "version": item.version,
            }
            for index, item in entries.values()
        ])
        return inventory_summary(evidence_id, len(entries), digest, len(document.software))


def inventory_summary(evidence_id, count, digest, entry_count, duplicate=False):
    return {
        "evidence_id": evidence_id,
        "observation_count": count,
        "payload_sha256": digest,
        "duplicate": duplicate,
        "duplicate_entries": entry_count - count,
    }
