"""One exact-domain record lookup through Google Public DNS."""

import json
from ipaddress import ip_address

import httpx

from app.connectors.domain_records import (
    DomainObservation, DomainRecordsConnector, DomainResponse,
    canonical_record_name, fetch_domain_json, unique_fields,
)

ENDPOINT = "https://dns.google/resolve"
NS_TYPE = 2
RECORD_TYPES = {"A": 1, "AAAA": 28, "NS": NS_TYPE, "MX": 15, "CNAME": 5}
PREDICATES = {"A": "has_ipv4_address", "AAAA": "has_ipv6_address", "NS": "has_nameserver",
              "MX": "has_mail_exchanger", "CNAME": "has_dns_alias"}
RESPONSE_FIELDS = {"Status", "TC", "RD", "RA", "AD", "CD", "Question", "Answer"}
EXCLUDED_FIELDS = {"Authority", "Comment", "edns_client_subnet"}


class GoogleDNSConnector(DomainRecordsConnector):
    name = "google_dns"
    description = "Google Public DNS over HTTPS nameserver lookup"
    source_label = "Google Public DNS"
    privacy_url = "https://developers.google.com/speed/public-dns/privacy"

    def __init__(self, transport: httpx.AsyncBaseTransport | None = None):
        self.transport = transport
        self.record_type = "NS"

    async def collect_domain(self, domain: str, max_bytes: int) -> DomainResponse:
        domain = canonical_record_name(domain)
        payload = await fetch_domain_json(
            ENDPOINT, max_bytes, self.transport, {"application/dns-json", "application/json"},
            params={"name": domain, "type": self.record_type, "edns_client_subnet": "0.0.0.0/0"},
        )
        return parse_response(payload, domain, self.record_type)


def parse_response(payload: bytes, domain: str, record_type: str = "NS") -> DomainResponse:
    requested = RECORD_TYPES[record_type]
    data = json.loads(payload.decode("utf-8"), object_pairs_hook=unique_fields)
    if not isinstance(data, dict) or data.keys() - RESPONSE_FIELDS - EXCLUDED_FIELDS:
        raise ValueError("DNS response contains unsupported fields.")
    flags = ("TC", "RD", "RA", "AD", "CD")
    if any(key in data and type(data[key]) is not bool for key in flags) or data.get("TC"):
        raise ValueError("Invalid or truncated DNS response.")
    status = data.get("Status")
    if type(status) is not int or status not in {0, 3}:
        raise ValueError("Resolver did not provide a usable answer.")
    question = data.get("Question")
    if not isinstance(question, list) or len(question) != 1 or not isinstance(question[0], dict):
        raise ValueError("DNS response does not identify one question.")
    query = question[0]
    if query.keys() != {"name", "type"} or canonical_record_name(query["name"]) != domain or type(query["type"]) is not int or query["type"] != requested:
        raise ValueError("DNS response does not match the requested lookup.")

    answers = data.get("Answer", [])
    if not isinstance(answers, list) or len(answers) > 100:
        raise ValueError("Invalid DNS answer list.")
    observations = []
    retained = []
    for record in answers:
        if not isinstance(record, dict) or record.keys() != {"name", "type", "TTL", "data"}:
            raise ValueError("Unsupported DNS answer fields.")
        if status != 0 or type(record["type"]) is not int:
            raise ValueError("Unexpected DNS answer.")
        owner = canonical_record_name(record["name"])
        if record_type != "NS" and (owner != domain or record["type"] != requested):
            continue
        if owner != domain or record["type"] != requested:
            raise ValueError("Unexpected DNS answer.")
        if type(record["TTL"]) is not int or not 0 <= record["TTL"] <= 2**31 - 1:
            raise ValueError("Invalid DNS TTL.")
        value = record["data"]
        kind = "domain"
        if record_type in {"A", "AAAA"}:
            if not isinstance(value, str) or "%" in value:
                raise ValueError("Invalid DNS address.")
            address = ip_address(value)
            if address.version != (4 if record_type == "A" else 6):
                raise ValueError("DNS address family does not match the query.")
            target, kind = str(address), "ip_address"
        elif record_type == "MX":
            if not isinstance(value, str) or len(value) > 264:
                raise ValueError("Invalid mail exchanger.")
            parts = value.split()
            if (len(parts) != 2 or not parts[0].isascii() or not parts[0].isdecimal()
                    or len(parts[0]) > 5 or int(parts[0]) > 65535):
                raise ValueError("Invalid mail exchanger priority.")
            if parts[1] == "." and int(parts[0]) == 0:
                target = "."
            else:
                target = canonical_record_name(parts[1])
        else:
            target = canonical_record_name(value)
        observations.append(DomainObservation(PREDICATES[record_type], target, f"/Answer/{len(retained)}", kind))
        retained.append(record)

    # Authority/diagnostic fields may include information outside our policy.
    is_extract = bool(data.keys() & EXCLUDED_FIELDS) or len(retained) != len(answers)
    if is_extract:
        if "Answer" in data:
            data["Answer"] = retained
        payload = json.dumps({key: value for key, value in data.items() if key in RESPONSE_FIELDS},
                             separators=(",", ":")).encode("utf-8")
    return DomainResponse(payload, tuple(observations), is_extract)
