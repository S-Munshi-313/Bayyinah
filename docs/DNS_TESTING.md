# DNS Intelligence browser verification

After following [Installation](INSTALLATION.md) and stopping the normal launcher, run this from the repository root:

```powershell
.\.venv\Scripts\python.exe .\docs\fixtures\run-dns-demo.py
```

After installing Bayyinah, keep the local demo launcher running and open the case addresses it prints on the same computer. Each fictional case is already scope-confirmed.

| Fictional case | Record types to select | Expected result |
|---|---|---|
| `dns-demo.test` | A, AAAA, NS, MX | `192.0.2.10`, `2001:db8::10`, `ns1.example.test.`, and `10 mail.example.test.` |
| `dns-demo-alias.test` | CNAME | `alias-target.example.test.` |
| `dns-demo-empty.test` | A | No matching records returned for this name |
| `dns-demo-failure.test` | A | Failed with a simulated resolver HTTP 502 and no new DNS evidence |

1. Open the demo workspace and select one of the four cases above. In **Domain collection**, choose the listed record type and click **Look up DNS record**. Wait at least six seconds between requests, including when switching cases.
2. Under **DNS intelligence**, check the expected outcome. For a successful or empty response, expand **Evidence details** and follow the evidence link to see the saved response and digest.
3. Open **Observations** in a successful case to see the evidence-backed record. Empty and failed responses produce no observations. The failed run appears in the collection panel.
4. Open the readable report, then click **Download JSON**. Check `dns_records` for matching results and evidence references. The latest failed run is described separately.

The demo uses fictional records and a disposable database. All resolver responses come from the local fixture. Use the printed fictional cases for testing. The original launcher returned fixture HTTP 404 for every other domain. Stop the demo with Ctrl+C.
