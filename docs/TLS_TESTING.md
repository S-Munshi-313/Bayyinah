# Certificate Intelligence browser verification

## Automatic lookup with fictional records

After following [Installation](INSTALLATION.md) and stopping the normal launcher, run `.\.venv\Scripts\python.exe .\docs\fixtures\run-certificate-demo.py` from the repository root. While the local demo is running, open the addresses it prints on the same computer. In **Certificates**, click **Look up public certificates**. Wait at least six seconds between requests.

- `tls-demo.test` shows Fictional CA, validity dates, and the in-scope name. Open **Evidence details**, then compare **Public certificate intelligence** in the readable report with `public_certificates` in the JSON export.
- `tls-empty.test` shows an empty lookup with supporting evidence.
- `tls-failure.test` shows a simulated provider failure.

The launcher uses a temporary database and intercepts all certificate requests locally.

For Subdomain Intelligence, open the printed case for `tls-demo.test` and select **Public subdomain records**, then choose **Look up public subdomain records**. Expect `www.tls-demo.test` and its evidence link. Compare the readable report and the JSON report's `public_subdomains` entry.

## Offline certificate intake test

The normal workspace does not provide a PEM upload form. With the virtual environment active, run `python -m pytest -q backend/tests/test_certificates.py` from the project root. The [certificate tests](../backend/tests/test_certificates.py) use [tls-demo.pem](fixtures/tls-demo.pem), a fictional self-signed certificate. The backend preserves the original PEM, which can contain names outside the investigation.
