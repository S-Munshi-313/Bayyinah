# Passive Network Intelligence

## Shodan access review

- The [Shodan host API](https://developer.shodan.io/api) looks up previously indexed services by IP. A free account provides a key, but [host lookups require Membership or eligible access](https://help.shodan.io/developer-fundamentals/looking-up-ip-info).
- [InternetDB](https://internetdb.shodan.io/) is keyless, updates weekly, and is free for non-commercial use. Its documented response does not supply per-service observation timestamps. Bayyinah could only record retrieval time for that response.
- The [Shodan terms](https://static.shodan.io/legal/terms.html) require attribution and limit copying and redistribution. The public documentation reviewed did not establish an endpoint-specific request budget or grant a general right to cache records or embed them in downloadable reports. Confirm the intended use, retention and export rights, and account limits before enabling live collection.

## Integration requirements

Reuse saved, scoped DNS evidence to identify an explicitly authorized public IP. DNS associations on shared hosting or CDN addresses do not establish service ownership. Show provider observations and retrieval times separately. Treat older observations as potentially stale and empty results as incomplete coverage. Keep the API key server-side and redact it from logs, errors, and evidence. Use saved evidence only within permitted retention terms. Allow explicit refresh within account limits, honor provider throttling and Retry-After, and keep provider data separate from independently verified observations.

Verify successful, empty, unauthorized, rate-limited and stale responses with controlled fixtures before one permitted live lookup of an authorized asset. Verify provenance in both reports. No live provider adapter is enabled.

The Nmap fixtures and scoped JSON/XML processing remain available to backend tests. The normal workspace displays existing records with their original source attribution and explains why passive provider data is unavailable.
