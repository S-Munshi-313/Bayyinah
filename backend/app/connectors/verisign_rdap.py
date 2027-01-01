"""One public registry lookup for the exact confirmed .com or .net domain."""

import json
from datetime import datetime, timezone

import httpx

from app.connectors.domain_records import (
    DomainRecordsConnector, DomainResponse, RegistrationObservation,
    canonical_record_name, fetch_domain_json, unique_fields,
)

BASE = "https://rdap.verisign.com"
EVENT_FIELDS = {
    "registration": "registered_at",
    "expiration": "registry_expires_at",
    "registrar expiration": "registrar_expires_at",
    "last changed": "last_changed_at",
}
STATUSES = {
    "active", "inactive", "locked", "pending create", "pending delete",
    "pending renew", "pending restore", "pending transfer", "pending update",
    "client delete prohibited", "client hold", "client renew prohibited",
    "client transfer prohibited", "client update prohibited", "server delete prohibited",
    "server hold", "server renew prohibited", "server transfer prohibited", "server update prohibited",
    "redemption period", "add period", "auto renew period", "renew period",
    "transfer period", "associated", "ok",
}


class VerisignRDAPConnector(DomainRecordsConnector):
    name = "verisign_rdap"
    description = "Verisign public domain registration evidence"
    source_label = "Verisign RDAP"
    privacy_url = "https://www.verisign.com/legal-center/rdap-terms/"
    operation = "public registration lookup"
    policy_label = "Provider terms"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport

    @classmethod
    def supports_domain(cls, domain: str) -> bool:
        try:
            labels = canonical_record_name(domain).split(".")
        except ValueError:
            return False
        return len(labels) == 2 and labels[-1] in {"com", "net"}

    async def collect_domain(self, domain: str, max_bytes: int) -> DomainResponse:
        if not self.supports_domain(domain):
            raise ValueError("Select an exact registered .com or .net domain.")
        domain = canonical_record_name(domain)
        tld = domain.rsplit(".", 1)[-1]
        try:
            payload = await fetch_domain_json(
                f"{BASE}/{tld}/v1/domain/{domain}", max_bytes, self.transport,
                {"application/rdap+json", "application/json"},
            )
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
            return make_extract({"domain": domain, "http_status": 404}, [])
        return parse_registration(payload, domain)


def make_extract(fields, observations):
    payload = json.dumps(fields, separators=(",", ":")).encode("utf-8")
    return DomainResponse(payload, (), True, tuple(observations))


def list_field(record, key):
    values = record.get(key, [])
    if not isinstance(values, list) or len(values) > 100:
        raise ValueError("Unexpected registration field.")
    return values


def parse_registration(payload: bytes, domain: str) -> DomainResponse:
    record = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_fields)
    if (not isinstance(record, dict) or record.get("objectClassName") != "domain"
            or canonical_record_name(record.get("ldhName")) != domain):
        raise ValueError("Registry response does not match the scoped domain.")

    fields = {"domain": domain}
    observations = []
    statuses = sorted({status for status in list_field(record, "status")
                       if isinstance(status, str) and status in STATUSES})
    if statuses:
        fields["status"] = statuses
        observations.extend(RegistrationObservation("status", status, f"/status/{i}")
                            for i, status in enumerate(statuses))

    registrar_ids = set()
    for entity in list_field(record, "entities"):
        if not isinstance(entity, dict) or "registrar" not in list_field(entity, "roles"):
            continue
        for identifier in list_field(entity, "publicIDs"):
            if not isinstance(identifier, dict) or identifier.get("type") != "IANA Registrar ID":
                continue
            value = identifier.get("identifier")
            if isinstance(value, str) and value.isascii() and value.isdecimal() and 0 < int(value) < 10**10:
                registrar_ids.add(str(int(value)))
    if len(registrar_ids) > 1:
        raise ValueError("Conflicting registrar identifiers.")
    if registrar_ids:
        registrar_id = registrar_ids.pop()
        fields["registrar_iana_id"] = registrar_id
        observations.append(RegistrationObservation("registrar_iana_id", registrar_id, "/registrar_iana_id"))

    # Keep only public hostnames and the registry's delegation flag.
    nameservers = set()
    for server in list_field(record, "nameservers"):
        if isinstance(server, dict):
            try:
                name = canonical_record_name(server.get("ldhName"))
                if len(name) <= 100:
                    nameservers.add(name)
            except ValueError:
                continue
    if nameservers:
        fields["nameservers"] = sorted(nameservers)
        observations.extend(RegistrationObservation("nameservers", name, f"/nameservers/{index}")
                            for index, name in enumerate(fields["nameservers"]))
    dnssec = record.get("secureDNS")
    if isinstance(dnssec, dict) and type(dnssec.get("delegationSigned")) is bool:
        signed = dnssec["delegationSigned"]
        fields["dnssec_delegation_signed"] = signed
        observations.append(RegistrationObservation("dnssec_delegation_signed", str(signed).lower(),
                                                    "/dnssec_delegation_signed"))

    dates: dict[str, str] = {}
    for event in list_field(record, "events"):
        if not isinstance(event, dict) or not isinstance(event.get("eventAction"), str):
            continue
        field = EVENT_FIELDS.get(event["eventAction"])
        value = event.get("eventDate")
        if field is None or not isinstance(value, str) or len(value) > 40:
            continue
        date = datetime.fromisoformat(value)
        if date.tzinfo is None:
            raise ValueError("Registry date lacks timezone.")
        normalized = date.astimezone(timezone.utc).isoformat()
        if field in dates and dates[field] != normalized:
            raise ValueError("Conflicting registration timestamps.")
        dates[field] = normalized
    for field, value in sorted(dates.items()):
        fields[field] = value
        observations.append(RegistrationObservation(field, value, "/" + field))

    return make_extract(fields, observations)
