# Certificate Intelligence browser verification

## Automatic lookup with fictional records

After building the frontend, run `.\.venv\Scripts\python.exe .\docs\fixtures\run-certificate-demo.py` from the repository root. Open the printed links on port 8004. In **Certificates**, click **Look up public certificates**. Wait at least six seconds between requests.

- `tls-demo.test` shows Fictional CA, validity dates, and the in-scope name. Open **Evidence details**, then compare **Public certificate intelligence** in the readable report with `public_certificates` in the JSON export.
- `tls-empty.test` shows an empty lookup with supporting evidence.
- `tls-failure.test` shows a simulated provider failure.

The launcher uses a temporary database and intercepts all certificate requests locally.

For Subdomain Intelligence, open [the synthetic overview](http://127.0.0.1:8004/workspace/?investigation=1&source=subdomains) and choose **Look up public subdomain records**. Expect `www.tls-demo.test` and its evidence link. Compare the readable report and the JSON report's `public_subdomains` entry.

## Optional PEM upload

1. Run the current local backend and open the workspace. Create an investigation for `tls-demo.test` and confirm scope with operator label `Synthetic tester` and authorization reference `Fictional certificate fixture`.
2. Open **Certificates**, enter `Synthetic TLS` as the source label, and upload [tls-demo.pem](fixtures/tls-demo.pem).
3. Check the issuer, stated validity dates, and in-scope name `tls-demo.test`. The summary excludes the unrelated SAN in the supplied file. The fixture is a fictional self-signed certificate.
4. Expand **Evidence details**. Check the certificate fingerprint and open the evidence preview for the original PEM and its upload digest. Upload the same file with the same source again and confirm the list still has one record.
5. Open the readable report and download JSON. Find **Certificate intelligence** in the readable report and `sections.certificates` in JSON.
6. Try the same file in a separate confirmed investigation for `unrelated.test`. The upload should be rejected.

The workflow makes no external requests. Upload only public certificates that you are authorized to retain. Original evidence includes the full PEM, and it may contain names outside the investigation even though the summary displays only in-scope DNS names.
