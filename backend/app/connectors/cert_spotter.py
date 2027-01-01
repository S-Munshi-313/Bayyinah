"""Bounded exact-name certificate transparency lookup."""
import json
import re
from datetime import datetime, timezone

from app.connectors.domain_records import DomainRecordsConnector, DomainResponse, canonical_record_name, fetch_domain_json, unique_fields


class CertSpotterConnector(DomainRecordsConnector):
    name = "cert_spotter"
    description = "Cert Spotter public certificate issuance search"
    source_label = "Cert Spotter"
    privacy_url = "https://sslmate.com/help/reference/ct_search_api_v1"
    operation = "public certificate lookup"
    policy_label = "Provider documentation"
    include_subdomains = False

    def __init__(self, transport=None):
        self.transport = transport

    async def collect_domain(self, domain, max_bytes):
        domain = canonical_record_name(domain)
        raw = await fetch_domain_json(
            "https://api.certspotter.com/v1/issuances", max_bytes, self.transport,
            {"application/json"}, params=[("domain", domain), ("include_subdomains", str(self.include_subdomains).lower()),
                                          ("match_wildcards", "false"), ("expand", "dns_names"), ("expand", "issuer")],
        )
        rows = json.loads(raw, object_pairs_hook=unique_fields)
        if not isinstance(rows, list) or len(rows) > 1000:
            raise ValueError("Unexpected issuance response.")
        retained = {}
        for row in rows:
            if not isinstance(row, dict) or not isinstance(row.get("dns_names"), list):
                raise ValueError("Invalid issuance record.")
            names = set()
            for value in row["dns_names"]:
                try:
                    name = canonical_record_name(value)
                except ValueError:
                    continue
                if (name.endswith("." + domain) if self.include_subdomains else name == domain):
                    names.add(name)
            if not names:
                continue
            try:
                start, end = (datetime.fromisoformat(row[key]) for key in ("not_before", "not_after"))
                if start.utcoffset() is None or end.utcoffset() is None or start > end:
                    raise ValueError("Invalid issuance dates.")
                identifier = row["id"]
                if not isinstance(identifier, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,100}", identifier):
                    raise ValueError("Invalid issuance ID.")
            except (TypeError, KeyError, OverflowError) as exc:
                raise ValueError("Invalid issuance record.") from exc
            issuer = row.get("issuer")
            label = issuer.get("friendly_name") if isinstance(issuer, dict) else None
            digest = row.get("cert_sha256")
            item = {
                "id": identifier, "names": sorted(names),
                "issuer": {"organizationName": label} if isinstance(label, str) and 0 < len(label) <= 200 and label.isprintable() else {},
                "valid_from": start.astimezone(timezone.utc).isoformat(),
                "valid_until": end.astimezone(timezone.utc).isoformat(),
            }
            if isinstance(digest, str) and re.fullmatch(r"[0-9a-fA-F]{64}", digest):
                item["certificate_sha256"] = digest.lower()
            if identifier in retained and retained[identifier] != item:
                raise ValueError("Conflicting issuance records.")
            retained[identifier] = item
        payload = json.dumps({"domain": domain, "issuances": list(retained.values()), "coverage": "first_page"},
                             separators=(",", ":")).encode()
        if len(payload) > max_bytes:
            raise ValueError("Issuance extract exceeds the evidence limit.")
        return DomainResponse(payload, (), True, record_count=len(retained))


class CertSpotterSubdomainConnector(CertSpotterConnector):
    name = "cert_spotter_subdomains"
    operation = "public subdomain record lookup"
    include_subdomains = True
