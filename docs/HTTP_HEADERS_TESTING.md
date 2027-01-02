# HTTP security headers verification

For an authorized public website, set `HTTP_HEADERS_AUTHORIZED_HOST` to the exact investigation domain and restart the local backend. **Assess HTTP headers** checks the HTTPS homepage, validates its certificate, and stops at the first response. It accepts only public unicast addresses and retains an allowlisted extract. A complete HTTPS success earns a Bayyinah coverage grade based on presence alone. Six headers earn A, five B, four C, three D, two E, and zero or one F. Redirects, incomplete extracts, and HTTP responses remain ungraded.

Run the fictional site with `.\.venv\Scripts\python.exe .\docs\fixtures\serve-http-headers-demo.py`. For this isolated test, set `HTTP_HEADERS_FIXTURE_PORT` to the loopback port specified in [the fixture script](fixtures/serve-http-headers-demo.py) before starting the test backend.

1. Create and confirm an investigation for `headers-demo.test`. Open **HTTP security headers** and click **Assess HTTP headers**.
2. Check that three headers are observed and three are absent. Review the explanations and suggested improvements. The fixture uses HTTP, so absence of HSTS on this response does not establish the HTTPS site's HSTS policy.
3. Expand **Supporting evidence** and check the source, observation time, and retained JSON. Verify the readable report and the JSON export under `sections.http_headers`.
4. Stop the fixture and retry. Expect a source-unavailable error. Open any other investigation and check that it explains why automatic collection is unavailable.

The collector sends one request to the configured IPv4 loopback port at a fixed path, uses only the dedicated fixture investigation, and leaves redirects unfollowed. It preserves an allowlisted extract and redacts complex values before storage. Cookie fields and body bytes are excluded. Reporting describes presence in one response without producing a security grade.

The existing scoped backend intake can still process previously authorized response extracts. The normal workspace has no file upload form.
