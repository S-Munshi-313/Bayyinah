"""A deliberately fictional dispute with independent sources and an open question."""


def archive_story():
    cards, links = [], []

    def add(key, kind, title, text, source, col, row, status="Unreviewed", reason="", day=None, **extra):
        cards.append(dict(id=key, kind=kind, title=title, text=text, source=source,
                          x=col * 398, y=row * 262, width=270, height=174,
                          status=status, reason=reason, event=day, **extra))

    add("ledger", "document", "Accession register", "Box 17 · Glass negatives. Signed out to Conservation, 14 May at 09:10.",
        "North Quay Archive · Register 04 / p. 17", 0, 0, "Verified",
        "The original entry and its carbon copy agree on the date and signature.", "2025-05-14",
        published="2025-05-14", tag="Custody")
    add("archive", "organization", "North Quay Archive", "Custodian of the harbour collection. The reading room closed for repairs on 14 May.",
        "Fictional institutional directory", 1, 0, "Corroborated", "Listed on the register and closure notice.")
    add("notice", "website", "Reading room closure", "Public access suspended from 14 to 16 May. Staff transfers may continue.",
        "North Quay · Public notices", 2, 0, "Verified", "Saved notice matches the printed circular.",
        "2025-05-14", url="https://north-quay.example/notices/14", published="2025-05-12")
    add("porter", "person", "Idris Vale", "Evening porter assigned to the west entrance on 14 May.",
        "Shift roster · Desk B", 3, 0, tag="Witness")
    add("manifest", "evidence", "Transfer slip 017", "Crate 71 received at the annex at 10:40. The copy shows a correction in pencil.",
        "Annex intake book · folio 8", 0, 1, "Disputed", "The number differs from the accession register.",
        "2025-05-14", tag="Custody")
    add("box", "event", "Box 17 goes missing", "A shelf check finds an empty space in the harbour collection. No return entry appears in the register.",
        "Audit memo · NQ-18", 1, 1, "Corroborated", "An audit memo and a shelf photograph record the gap.",
        "2025-05-16", tag="Key event")
    add("account", "statement", "“Nothing left the building”", "Idris recalls that no crates passed through the west entrance during his evening shift.",
        "Interview transcript · I-02", 2, 1, "Inconclusive", "The porter observed one exit and only the evening shift.",
        "2025-05-17", tag="Interview")
    add("log", "document", "East lift log", "09:32 · trolley carrying one conservation crate. The operator recorded no crate number.",
        "Maintenance desk · Lift 2", 3, 1, "Unverified", "Only a transcription is available.", "2025-05-14")
    add("curator", "person", "Mira Sen", "Collections assistant who countersigned the morning transfer.",
        "Fictional staff register", 0, 2)
    add("theory", "hypothesis", "A transposed number?", "The annex may have indexed Box 17 as 71. The transfer remains unconfirmed.",
        "Investigator interpretation", 1, 2, "Inconclusive", "The slip lacks an item description and a second signature.")
    add("next", "note", "Follow up with the annex", "Compare the annex intake copy with the original. Request a shelf check for both numbers.",
        "Investigator notebook", 2, 2)
    add("annex", "location", "East conservation annex", "Temporary storage for the harbour collection during repairs.",
        "Floor plan · Drawing 06", 3, 2)
    for a, b, label, kind in [
        ("ledger", "archive", "Held by", "related"), ("archive", "notice", "Published", "related"),
        ("porter", "account", "Stated", "related"), ("ledger", "manifest", "Number differs", "conflicts"),
        ("manifest", "box", "Last record", "related"), ("box", "theory", "Raises question", "related"),
        ("account", "box", "Challenges", "conflicts"), ("log", "account", "Other exit", "conflicts"),
        ("curator", "manifest", "Countersigned", "related"), ("manifest", "theory", "Supports", "supports"),
        ("next", "theory", "Tests", "related"), ("log", "annex", "Leads to", "related"),
        ("next", "annex", "Check shelves", "related"), ("notice", "account", "Limits scope", "related")]:
        links.append(dict(id=a + "-" + b, source=a, target=b, label=label, kind=kind))
    return dict(title="The Missing Archive", revision=0, cards=cards, links=links,
                objective="Trace the last documented movement of Box 17 and assess whether a cataloguing error explains its disappearance.",
                conclusion="The transfer is documented, but the destination of Box 17 remains uncertain. "
                           "Check both shelf numbers and obtain a countersigned receipt before closing the investigation.")
