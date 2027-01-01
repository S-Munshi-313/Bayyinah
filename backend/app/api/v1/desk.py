"""Local case snapshots. One optimistic transaction owns the cards, layout and links."""
import base64
import binascii
import hashlib
import json
from datetime import date, datetime, timezone
from typing import Annotated, Literal
from uuid import uuid4

import sqlalchemy as sa
from fastapi import APIRouter, Depends, HTTPException, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy.orm import Session

from app.api.v1.investigations import require_local_development, require_local_setup
from app.db.session import get_db
from app.models.desk import cards, cases, files, history, links
from app.models.investigations import evidence, investigations
from app.services.investigations import set_archive_status, InvestigationError

router = APIRouter(prefix="/cases", tags=["Investigation Desk"])
Database = Annotated[Session, Depends(get_db)]
read = [Depends(require_local_development)]
write = [Depends(require_local_setup)]
Key = Annotated[str, Field(pattern=r"^[A-Za-z0-9_-]{1,48}$")]
Title = Annotated[str, Field(min_length=1, max_length=160, pattern=r"\S")]
Body = Annotated[str, Field(max_length=16000)]
Coord = Annotated[float, Field(ge=-1000000, le=1000000)]
Kind = Literal["note", "evidence", "website", "statement", "hypothesis", "event",
               "person", "organization", "document", "image", "location"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class Metadata(Input):
    title: Title
    objective: Body = ""


class Camera(Input):
    x: Coord = 0
    y: Coord = 0
    zoom: float = Field(default=1, ge=0.08, le=3)


class Proof(Input):
    title: Title
    context: str = Field(default="", max_length=2000)
    order: int = Field(ge=1, le=1000)


class Confidence(Input):
    score: int = Field(strict=True, ge=0, le=100)
    reason: str = Field(min_length=1, max_length=2000, pattern=r"\S")


class ReportDetails(Input):
    investigator: str = Field(default="", max_length=200)
    reference: str = Field(default="", max_length=120)
    classification: str = Field(default="", max_length=100)
    issued: date | None = None
    summary: Body | None = None


class Card(Input):
    assessment_id: int | None = Field(default=None, gt=0)
    parent: Key | None = None
    viewport: Camera | None = None
    finding: bool = False
    confidence: Confidence | None = None
    category: Literal["POC", "Technical"] | None = None
    severity: Literal["Low", "Medium", "High", "Critical"] | None = None
    poc: Proof | None = None
    id: Key
    kind: Kind
    title: Title
    text: Body = ""
    source: str = Field(default="", max_length=500)
    url: str = Field(default="", max_length=2048)
    event: date | None = None
    published: date | None = None
    notes: Body = ""
    tag: str = Field(default="", max_length=60)
    status: Literal["Unreviewed", "Unverified", "Corroborated", "Verified",
                    "Disputed", "Inconclusive", "Rejected"] = "Unreviewed"
    reason: Body = ""
    x: Coord
    y: Coord
    width: int = Field(default=270, ge=212, le=1500)
    height: int = Field(default=174, ge=132, le=1500)
    file: str | None = Field(default=None, pattern="^[a-f0-9]{64}$")
    evidence_id: int | None = Field(default=None, gt=0)

    @model_validator(mode="after")
    def review(self):
        if self.status != "Unreviewed" and not self.reason.strip():
            raise ValueError("Give a reason for this review.")
        return self


class Link(Input):
    id: Key
    source: Key
    target: Key
    label: str = Field(min_length=1, max_length=120, pattern=r"\S")
    kind: Literal["related", "supports", "conflicts"] = "related"
    description: Body = ""


class CanvasText(Input):
    id: Key
    parent: Key | None = None
    graph: bool = False
    text: str = Field(max_length=2000)
    x: Coord
    y: Coord
    width: int = Field(default=310, ge=100, le=2000)
    height: int = Field(default=90, ge=44, le=1500)
    size: int = Field(default=20, ge=10, le=96)
    color: str = Field(default="#dbbc81", pattern="^#[0-9a-fA-F]{6}$")
    align: Literal["left", "center", "right"] = "left"
    bold: bool = False
    italic: bool = False
    underline: bool = False


class Board(Metadata):
    annotations: list[CanvasText] = Field(default_factory=list, max_length=250)
    report: ReportDetails = Field(default_factory=ReportDetails)
    revision: int = Field(ge=0)
    conclusion: Body = ""
    camera: Camera = Field(default_factory=Camera)
    cards: list[Card] = Field(max_length=1000)
    links: list[Link] = Field(max_length=3000)

    @model_validator(mode="after")
    def graph(self):
        ids = {c.id for c in self.cards}
        if len(ids) != len(self.cards) or len({e.id for e in self.links}) != len(self.links):
            raise ValueError("Duplicate card or connection ID.")
        if len({t.id for t in self.annotations}) != len(self.annotations):
            raise ValueError("Duplicate annotation ID.")
        if any(t.parent and (t.graph or t.parent not in ids) for t in self.annotations):
            raise ValueError("Invalid annotation desk.")
        parents = {c.id: c.parent for c in self.cards}
        for card in self.cards:
            if card.assessment_id and not card.evidence_id:
                raise ValueError("Assessment requires inventory evidence.")
            seen = {card.id}
            parent = card.parent
            while parent:
                if parent not in parents or parent in seen:
                    raise ValueError("Submaps must have an existing parent and cannot form a cycle.")
                seen.add(parent)
                parent = parents[parent]
        for edge in self.links:
            if edge.source == edge.target or not {edge.source, edge.target} <= ids:
                raise ValueError("Both ends must be different cards on this Desk.")
        return self


def now():
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds")


def case_row(db, key):
    row = db.execute(sa.select(cases).where(cases.c.id == key)).mappings().first()
    if not row:
        raise HTTPException(404, "Investigation unavailable.")
    return row


def create(db, body, demo=False):
    stamp = now()
    key = uuid4().hex
    db.execute(cases.insert().values(id=key, **body.model_dump(), conclusion="", archived=False,
                                     revision=0, demo=demo, created=stamp, updated=stamp, camera=dict(x=0,y=0,zoom=1)))
    return key


@router.get("", dependencies=read)
def dashboard(db: Database):
    result = {r.id: {**r, "count": 0, "review": 0, "search": []} for r in
              db.execute(sa.select(cases).order_by(cases.c.updated.desc())).mappings()}
    for key, details in db.execute(sa.select(cards.c.case_id, cards.c.details).where(~cards.c.removed)):
        row = result[key]
        row["count"] += 1
        row["review"] += details["status"] in ("Unreviewed", "Unverified", "Disputed", "Inconclusive")
        row["search"].append(" ".join(str(s) for s in details.values() if s))
    for key, label, description in db.execute(sa.select(links.c.case_id, links.c.label, links.c.description)):
        result[key]["search"].append(label + " " + description)
    for key, name in db.execute(sa.select(files.c.case_id, files.c.name)):
        result[key]["search"].append(name)
    return list(result.values())


@router.post("", dependencies=write, status_code=201)
def new_case(body: Metadata, db: Database):
    with db.begin():
        return {"id": create(db, body)}


@router.post("/demo", dependencies=write)
@router.post("/training", dependencies=write, include_in_schema=False)
def demo(db: Database):
    from app.services.sakura_training import exercise, plate

    key = "sakura-demonstration"
    with db.begin():
        db.execute(cases.update().where(sa.false()).values(demo=True))
        if not db.scalar(sa.select(cases.c.id).where(cases.c.id == key)):
            stamp = now()
            db.execute(cases.insert().values(id=key, title="Training", objective="", conclusion="",
                                             revision=0, demo=True, archived=False, created=stamp,
                                             updated=stamp, camera={}))
            images = {}
            for code in ("tip-off", "taunt", "timeline"):
                content = plate(code)
                images[code] = hashlib.sha256(content).hexdigest()
                db.execute(files.insert().values(case_id=key, name="plate-"+code+".png", media="image/png",
                                                 content=content, digest=images[code], created=stamp))
            apply_board(db, key, Board.model_validate(exercise(images)))
            db.execute(cases.update().where(cases.c.id == key).values(camera={}))
    return {"id": key}


class Action(Metadata):
    revision: int
    archived: bool = False


@router.post("/{key}/manage", dependencies=write)
def manage(key: Key, body: Action, db: Database):
    with db.begin():
        updated = db.execute(cases.update().where(cases.c.id == key, cases.c.revision == body.revision)
                             .values(title=body.title, objective=body.objective, archived=body.archived,
                                     revision=body.revision + 1, updated=now()))
        if updated.rowcount != 1:
            raise HTTPException(409, "Investigation changed. Refresh before continuing.")
        row = case_row(db, key)
        if row.domain_id and body.archived != db.scalar(
                sa.select(investigations.c.archived_at.is_not(None))
                .where(investigations.c.id == row.domain_id)):
            try:
                set_archive_status(db, row.domain_id, body.archived)
            except InvestigationError as exc:
                raise HTTPException(exc.status_code, str(exc)) from exc
    return {"id": key}


@router.delete("/{key}", dependencies=write, status_code=204)
def delete_archived_case(key: Key, revision: int, confirmation: str, db: Database):
    if confirmation != "DELETE":
        raise HTTPException(422, "Type DELETE to confirm permanent deletion.")
    # One conditional write guards against restore or edit in another tab.
    # Domain investigations have their own evidence and retention checks.
    with db.begin():
        removed = db.execute(cases.delete().where(
            cases.c.id == key, cases.c.revision == revision, cases.c.archived,
            ~cases.c.demo, cases.c.domain_id.is_(None),
        ))
        if removed.rowcount != 1:
            raise HTTPException(409, "Refresh the archive. Only unchanged, archived Desk investigations can be deleted.")


@router.delete("/{key}/demo", dependencies=write, status_code=204)
def remove_demo(key: Key, revision: int, db: Database):
    with db.begin():
        if db.execute(cases.delete().where(cases.c.id == key, cases.c.demo,
                                           cases.c.revision == revision)).rowcount != 1:
            raise HTTPException(409, "Only the current fictional demonstration can be removed.")


def unpack(row):
    defaults = dict(assessment_id=None, poc=None, parent=None, viewport=None,
                    confidence=None, finding=False, category=None, severity=None)
    return dict(id=row.id, **(defaults | row.details | row.layout), original=row.original,
                digest=row.digest, created=row.created, updated=row.updated)


@router.get("/{key}", dependencies=read)
def load(key: Key, db: Database):
    row = case_row(db, key)
    items = db.execute(sa.select(cards).where(cards.c.case_id == key, ~cards.c.removed)
                       .order_by(cards.c.created, cards.c.id)).mappings()
    edges = db.execute(sa.select(links).where(links.c.case_id == key).order_by(links.c.id)).mappings()
    uploads = db.execute(sa.select(files.c.digest, files.c.name, files.c.media, files.c.created,
                                   sa.func.length(files.c.content).label("size")).where(files.c.case_id == key))
    sources = []
    if row.domain_id:
        sources = db.execute(sa.select(evidence.c.id, evidence.c.source_label, evidence.c.payload_sha256,
                                       evidence.c.source_event_at, evidence.c.ingested_at)
                             .where(evidence.c.investigation_id == row.domain_id)).mappings().all()
    return dict(**row, cards=[unpack(r) for r in items],
                links=[{k: v for k, v in e.items() if k != "case_id"} for e in edges],
                files=uploads.mappings().all(), sources=sources)


@router.get("/{key}/history", dependencies=read)
def revisions(key: Key, db: Database):
    case_row(db, key)
    return db.execute(sa.select(history).where(history.c.case_id == key)
                      .order_by(history.c.revision.desc())).mappings().all()


def record_summary(db, record, assessment_id):
    """Build the immutable excerpt from the scoped, digest-checked record only."""
    from app.models.inventory import saved_assessments, software_inventory
    from app.models.investigations import observations, entities
    from app.services import http_headers, network_evidence

    domain = record.investigation_id
    if assessment_id:
        assessment = db.scalar(sa.select(saved_assessments.c.result).where(
            saved_assessments.c.id == assessment_id, saved_assessments.c.investigation_id == domain))
        if not assessment or assessment["inventory"]["evidence_id"] != record.id:
            raise HTTPException(422, "Assessment does not match this evidence.")
        advisory = assessment["advisory"]
        return (f"{advisory['cve_id']} / {assessment['software']['product']} / "
                f"{assessment['status'].replace('_', ' ')}. {assessment['reason']} "
                f"Applicability does not establish exploitability. Inventory {assessment['inventory']['pointer']}, "
                f"advisory page {advisory['page_id']} {advisory['pointer']}.")
    if record.source_kind == http_headers.SOURCE:
        result = http_headers.describe(record)
        return " / ".join(f"{c['name']}: {c['state']}" for c in result.get("checks", []))
    if record.source_kind == network_evidence.SOURCE:
        ports = network_evidence.describe(record).get("ports", [])
        return f"{len(ports)} reported port records. No independent verification."
    details = db.execute(sa.select(observations.c.predicate, entities.c.canonical_value)
        .join(entities, observations.c.object_entity_id == entities.c.id)
        .where(observations.c.investigation_id == domain, observations.c.evidence_id == record.id,
               entities.c.investigation_id == domain).order_by(observations.c.id).limit(11)).all()
    if not details:
        details = db.execute(sa.select(software_inventory.c.product, software_inventory.c.version)
            .where(software_inventory.c.investigation_id == domain, software_inventory.c.evidence_id == record.id)
            .order_by(software_inventory.c.item_index).limit(11)).all()
    return " / ".join(f"{name.replace('_', ' ')}: {value or 'unknown'}" for name, value in details[:10]) + (
        " / Additional entries in original evidence" if len(details) > 10 else "")


def apply_board(db, key, body):
    stamp = now()
    revision = body.revision + 1
    previous_case = case_row(db, key)
    annotations = ([t.model_dump() for t in body.annotations] if "annotations" in body.model_fields_set
                   else previous_case.annotations)
    report = body.report.model_dump(mode="json", exclude_defaults=True) if "report" in body.model_fields_set else previous_case.report
    result = db.execute(cases.update().where(cases.c.id == key, cases.c.revision == body.revision,
                                             ~cases.c.archived).values(
        title=body.title, objective=body.objective, conclusion=body.conclusion, report=report, annotations=annotations,
        updated=stamp, revision=revision, camera=body.camera.model_dump()))
    if result.rowcount != 1:
        raise HTTPException(409, "Changed or archived in another window. Export your edits before reloading.")
    existing = {r.id: r for r in db.execute(sa.select(cards).where(cards.c.case_id == key)).mappings()}
    domain = case_row(db, key).domain_id
    changes, metadata = {}, {}
    if (previous_case.title, previous_case.objective, previous_case.conclusion, previous_case.report) != (
            body.title, body.objective, body.conclusion, report):
        changes["_case"] = {k: previous_case[k] for k in ("title", "objective", "conclusion", "report")}
    for card in body.cards:
        data = card.model_dump(mode="json", exclude={"id"})
        for field in ("assessment_id", "parent", "viewport", "confidence", "category", "severity", "finding"):
            if not data[field]:
                data.pop(field)
        if card.poc is None:
            data.pop("poc")
        elif card.kind != "image" or not card.file or not db.scalar(
            sa.select(files.c.digest).where(files.c.case_id == key, files.c.digest == card.file,
                                            files.c.media.like("image/%"))
        ):
            raise HTTPException(422, "Report images must reference an attached case image.")
        layout = {k: data.pop(k) for k in ("x", "y", "width", "height")}
        if "viewport" in data:
            layout["viewport"] = data.pop("viewport")
        old = existing.get(card.id)
        if old:
            if any(data.get(k) != old.details.get(k) for k in ("kind", "file", "evidence_id", "assessment_id")):
                raise HTTPException(409, "Original source references cannot be replaced.")
            if data != old.details or layout != old.layout or old.removed:
                values = dict(details=data, layout=layout, removed=False)
                if data != old.details or old.removed:
                    changes[card.id] = {"previous": old.details, "removed": old.removed}
                    values["updated"] = stamp
                    metadata[card.id] = {"updated": stamp}
                db.execute(cards.update().where(cards.c.case_id == key, cards.c.id == card.id).values(**values))
            continue
        if card.file and not db.scalar(sa.select(files.c.digest).where(
                files.c.case_id == key, files.c.digest == card.file)):
            raise HTTPException(422, "Attachment unavailable for this investigation.")
        original = {k: data[k] for k in ("title", "text", "source", "url", "event", "published", "file")}
        if card.evidence_id is not None:
            record = db.execute(sa.select(evidence).where(evidence.c.investigation_id == domain,
                                                           evidence.c.id == card.evidence_id)).mappings().first()
            if not record or hashlib.sha256(record.payload_bytes).hexdigest() != record.payload_sha256:
                raise HTTPException(422, "Source missing or integrity check failed.")
            original = dict(source=record.source_label, digest=record.payload_sha256,
                            captured=record.ingested_at.isoformat() + "Z", evidence_id=record.id,
                            result=record_summary(db, record, card.assessment_id))
        digest = hashlib.sha256(json.dumps(original, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        metadata[card.id] = dict(original=original, digest=digest, created=stamp, updated=stamp)
        db.execute(cards.insert().values(case_id=key, id=card.id, details=data, layout=layout,
                                         removed=False, **metadata[card.id]))
        changes[card.id] = {"created": True}
    removed = {k for k, r in existing.items() if not r.removed} - {c.id for c in body.cards}
    if removed:
        db.execute(cards.update().where(cards.c.case_id == key, cards.c.id.in_(removed)).values(removed=True))
        changes.update({k: {"previous": existing[k].details} for k in removed})
    previous = {r.id: {k: v for k, v in r.items() if k != "case_id"} for r in
                db.execute(sa.select(links).where(links.c.case_id == key)).mappings()}
    desired = {edge.id: edge.model_dump() for edge in body.links}
    if previous != desired:
        changes["_links"] = list(previous.values())
        db.execute(links.delete().where(links.c.case_id == key))
        if desired:
            db.execute(links.insert(), [dict(case_id=key, **item) for item in desired.values()])
    if changes:
        db.execute(history.insert().values(case_id=key, revision=revision, at=stamp, changes=changes))
    return dict(revision=revision, updated=stamp, metadata=metadata)


@router.post("/{key}", dependencies=write)
def save(key: Key, body: Board, db: Database):
    with db.begin():
        return apply_board(db, key, body)


class Attachment(Input):
    name: str = Field(min_length=1, max_length=180, pattern=r"^[^/\\:\x00-\x1f]+$")
    data: str = Field(max_length=7_000_000)


@router.post("/{key}/files", dependencies=write)
def attach(key: Key, body: Attachment, db: Database):
    try:
        raw = base64.b64decode(body.data, validate=True)
    except (ValueError, binascii.Error) as exc:
        raise HTTPException(422, "Invalid file encoding.") from exc
    if not 0 < len(raw) <= 5 * 1024 * 1024:
        raise HTTPException(413, "Choose a file up to 5 MiB.")
    extension = body.name.lower().split(".")[-1]
    formats = {"png": (b"\x89PNG\r\n\x1a\n", "image/png"), "jpg": (b"\xff\xd8\xff", "image/jpeg"),
               "jpeg": (b"\xff\xd8\xff", "image/jpeg"), "pdf": (b"%PDF-", "application/pdf")}
    if "." not in body.name or extension not in formats or not raw.startswith(formats[extension][0]) or body.name in (".", ".."):
        raise HTTPException(415, "Choose a PNG, JPEG or PDF matching its extension.")
    digest = hashlib.sha256(raw).hexdigest()
    with db.begin():
        ready = db.execute(cases.update().where(cases.c.id == key, ~cases.c.archived)
                           .values(updated=cases.c.updated))
        if not ready.rowcount:
            raise HTTPException(409, "Open an active investigation to attach files.")
        row = db.execute(sa.select(files.c.name, files.c.media, files.c.created).where(
            files.c.case_id == key, files.c.digest == digest)).first()
        if row:
            return dict(row._mapping, digest=digest, size=len(raw), duplicate=True)
        info = dict(name=body.name, media=formats[extension][1], digest=digest, created=now())
        db.execute(files.insert().values(case_id=key, content=raw, **info))
        return dict(**info, size=len(raw), duplicate=False)


@router.get("/{key}/files/{digest}", dependencies=read)
def preview(key: Key, digest: str, db: Database):
    row = db.execute(sa.select(files).where(files.c.case_id == key, files.c.digest == digest)).first()
    if not row:
        raise HTTPException(404, "Unknown file.")
    if hashlib.sha256(row.content).hexdigest() != digest:
        raise HTTPException(409, "File integrity check failed.")
    return Response(row.content, media_type=row.media, headers={
        "Content-Disposition": 'inline; filename="capture.' + row.name.split(".")[-1].lower() + '"',
        "Content-Security-Policy": "default-src 'none'; frame-ancestors 'self'; script-src 'none'",
        "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
    })


@router.post("/{key}/duplicate", dependencies=write, status_code=201)
def duplicate_case(key: Key, revision: int, db: Database):
    """Copy a general case into a new independent namespace. Never duplicate a domain scope."""
    with db.begin():
        db.execute(cases.update().where(sa.false()).values(demo=False))
        row = case_row(db, key)
        if row.demo or row.domain_id:
            raise HTTPException(409, "Only independent real cases can be duplicated.")
        if revision != row.revision:
            raise HTTPException(409, "Reload to copy the latest saved version.")
        clone = create(db, Metadata(title=("Copy of " + row.title)[:160], objective=row.objective))
        db.execute(cases.update().where(cases.c.id == clone)
                   .values(camera=row.camera, annotations=row.annotations, report=row.report, conclusion=row.conclusion, revision=1))
        for table in (files, cards, links):
            names = [col.name for col in table.c if col.name != "case_id"]
            query = sa.select(sa.literal(clone), *(table.c[name] for name in names)).where(table.c.case_id == key)
            if table is cards:
                query = query.where(~cards.c.removed)
            db.execute(table.insert().from_select(["case_id", *names], query))
        db.execute(history.insert().values(case_id=clone, revision=1, at=now(),
                                           changes={"_copied_from": dict(id=key, revision=revision)}))
    return {"id": clone}
