"""Conservative exact-version comparison against preserved NVD criteria."""

import json
import re
from hashlib import sha256

import sqlalchemy as sa

from app.models.advisory_sync import advisory_revisions, sync_pages
from app.models.inventory import saved_assessments, software_inventory
from app.models.investigations import evidence, entities
from app.services.inventory import SOURCE_KIND, SoftwareEntry, unique_object
from app.services.investigations import (
    InvestigationError, domain_in_scope, get_investigation, get_scope, lock_investigation, utc_now,
)

RULE = "nvd-cpe-exact-v1"
TOKEN = re.compile(r"[A-Za-z0-9_][A-Za-z0-9._-]{0,99}")
INSUFFICIENT = ("insufficient_evidence", "This revision lacks comparable exact-version conditions for the confirmed product.")


def exact_condition(match):
    if not isinstance(match, dict) or type(match.get("vulnerable")) is not bool:
        return None
    if set(match) - {"criteria", "vulnerable", "matchCriteriaId"}:
        return None
    criteria = match.get("criteria")
    if not isinstance(criteria, str):
        return None
    parts = criteria.split(":")
    if (len(parts) != 13 or parts[:2] != ["cpe", "2.3"] or parts[2] not in {"a", "o", "h"}
        or not all(TOKEN.fullmatch(value) for value in parts[3:6]) or parts[6:] != ["*"] * 7):
        return None
    return tuple(parts[2:5]), parts[5], match["vulnerable"]


def evaluate(cve, identity, version):
    if not version or not TOKEN.fullmatch(version):
        return "insufficient_evidence", "The inventory does not record a supported exact version."
    if cve.get("vulnStatus") not in {"Analyzed", "Modified"}:
        return "insufficient_evidence", "The NVD revision is not in a supported analysis status."
    configs = cve.get("configurations")
    if not isinstance(configs, list) or len(configs) != 1 or not isinstance(configs[0], dict):
        return INSUFFICIENT
    config = configs[0]
    nodes = config.get("nodes")
    if (set(config) - {"nodes", "operator", "negate"} or config.get("negate", False) is not False
        or config.get("operator", "OR") not in ("AND", "OR")
        or not isinstance(nodes, list) or len(nodes) != 1 or not isinstance(nodes[0], dict)):
        return INSUFFICIENT
    node = nodes[0]
    matches = node.get("cpeMatch")
    operator = node.get("operator")
    if (set(node) - {"operator", "negate", "cpeMatch"} or node.get("negate", False) is not False
        or operator not in ("AND", "OR") or not isinstance(matches, list) or not matches):
        return INSUFFICIENT
    parsed = [exact_condition(match) for match in matches]
    if any(condition is None for condition in parsed):
        return INSUFFICIENT
    targets = [item_version for product, item_version, vulnerable in parsed if vulnerable and product == identity]
    if not targets:
        return INSUFFICIENT
    if operator == "AND" and len(targets) == 1 and len(parsed) > 1 and all(
        product == identity if vulnerable else product != identity for product, _, vulnerable in parsed
    ):
        if targets[0] == version:
            return "potentially_applicable", "The exact version matches. Additional environmental requirements are unverified."
        return INSUFFICIENT
    if len(targets) != len(parsed) or (operator == "AND" and len(parsed) > 1):
        return INSUFFICIENT
    if version in targets:
        return "applicable", "The confirmed product and recorded version match an explicit NVD criterion."
    comparable = r"(?:0|[1-9][0-9]*)(?:\.(?:0|[1-9][0-9]*))+"
    if not all(re.fullmatch(comparable, value) and value.count(".") == version.count(".")
               for value in [version, *targets]):
        return "insufficient_evidence", "The version formats cannot be safely compared for exclusion."
    return "not_applicable", "The recorded version is outside the explicit exact-version list for this product in this revision."


def checked_json(payload, digest):
    if sha256(payload).hexdigest() != digest:
        raise ValueError("Evidence digest mismatch.")
    return json.loads(payload, object_pairs_hook=unique_object)


def assess(db, investigation_id, inventory_id, revision_id, identity):
    investigation = get_investigation(db, investigation_id)
    scope = get_scope(db, investigation_id)
    if scope is None or investigation["archived_at"] is not None:
        raise InvestigationError(409, "An active investigation with confirmed scope is required.")
    item = db.execute(sa.select(
        software_inventory, evidence.c.payload_bytes, evidence.c.payload_sha256,
        entities.c.canonical_value.label("asset"),
    ).join(evidence, sa.and_(
        evidence.c.id == software_inventory.c.evidence_id,
        evidence.c.investigation_id == software_inventory.c.investigation_id,
    )).join(entities, sa.and_(
        entities.c.id == software_inventory.c.asset_entity_id,
        entities.c.investigation_id == software_inventory.c.investigation_id,
    )).where(
        software_inventory.c.id == inventory_id, software_inventory.c.investigation_id == investigation_id,
        evidence.c.source_kind == SOURCE_KIND,
    )).mappings().one_or_none()
    revision = db.execute(sa.select(
        advisory_revisions, sync_pages.c.payload, sync_pages.c.sha256.label("page_sha256"),
    ).join(sync_pages).where(advisory_revisions.c.id == revision_id)).mappings().one_or_none()
    if item is None or revision is None:
        raise InvestigationError(404, "The inventory entry or advisory revision was not found.")
    if not domain_in_scope(item.asset, investigation["root_domain"], scope["include_subdomains"]):
        raise InvestigationError(409, "The inventory asset is outside confirmed scope.")
    try:
        document = checked_json(item.payload_bytes, item.payload_sha256)
        if item.item_index < 0:
            raise ValueError("Invalid inventory locator.")
        entry = SoftwareEntry.model_validate(document["software"][item.item_index])
        if (entry.asset, entry.vendor, entry.product, entry.version) != (item.asset, item.vendor, item.product, item.version):
            raise ValueError("Inventory entry mismatch.")
        page = checked_json(revision.payload, revision.page_sha256)
        if revision.entry_index < 0:
            raise ValueError("Invalid advisory locator.")
        cve = page["vulnerabilities"][revision.entry_index]["cve"]
        canonical = json.dumps(cve, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()
        if cve["id"] != revision.cve_id or sha256(canonical).hexdigest() != revision.sha256:
            raise ValueError("Advisory revision mismatch.")
    except (ValueError, TypeError, KeyError, IndexError, RecursionError) as exc:
        raise InvestigationError(409, "The saved evidence or record locator failed verification.") from exc
    status, reason = evaluate(cve, identity, entry.version)
    return {
        "status": status, "reason": reason, "rule": RULE, "confidence": "Not assessed",
        "identity": ":".join(identity),
        "software": {"asset": entry.asset, "product": entry.product, "version": entry.version},
        "inventory": {"evidence_id": item.evidence_id, "pointer": f"/software/{item.item_index}"},
        "advisory": {"cve_id": revision.cve_id, "page_id": revision.page_id,
                     "pointer": f"/vulnerabilities/{revision.entry_index}/cve"},
    }


def save(db, investigation_id, inventory_id, revision_id, identity):
    with db.begin():
        lock_investigation(db, investigation_id)
        result = assess(db, investigation_id, inventory_id, revision_id, identity)
        key = {
            "investigation_id": investigation_id, "inventory_id": inventory_id,
            "revision_id": revision_id, "identity": result["identity"], "rule": result["rule"],
        }
        match = sa.and_(*(saved_assessments.c[name] == value for name, value in key.items()))
        existing = db.execute(sa.select(saved_assessments).where(match)).mappings().one_or_none()
        if existing is not None:
            return dict(existing), False
        saved_at = utc_now()
        inserted = db.execute(saved_assessments.insert().values(**key, saved_at=saved_at, result=result))
        return {**key, "id": inserted.inserted_primary_key[0], "saved_at": saved_at, "result": result}, True
