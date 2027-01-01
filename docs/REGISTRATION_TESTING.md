# Registration Intelligence verification

1. Open the local workspace and create an investigation for `registration-demo.test`. Confirm scope with operator label `Synthetic tester` and authorization reference `Fictional registration fixtures`.
2. Open **Registration** and import [registration-observed.json](fixtures/registration-observed.json). Verify the registrar, nameservers, registration statuses, reported unsigned delegation, distinct expiry fields, and derived age and time until registry expiry. Registrar expiry is Unavailable.
3. Import [registration-earlier.json](fixtures/registration-earlier.json). The earlier registrar ID remains in **Saved registration observations**. The current ID stays 123 and there is no conflict.
4. Import [registration-conflict.json](fixtures/registration-conflict.json). Both claims convert to the same observation time. Registrar IANA ID shows **Conflicting evidence** with 123 and 456. Upload the file again and confirm no new evidence row appears.
5. Expand **Evidence details** and open both registrar ID evidence links. Check the source, timestamp, SHA-256, and retained JSON.
6. Open the readable report and find **Registration intelligence**. Download JSON and check `registration_summary` for matching field states, evidence IDs, and locators.

The fixtures are fictional. The .test case exercises structured intake outside .com and .net and makes no external requests. Existing Verisign history is specific to that source and is independent of these uploads.
