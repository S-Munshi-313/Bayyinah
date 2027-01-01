"""Paraphrased public training prompts, with original diagrams. No remote reads."""
from pathlib import Path
import struct
import zlib

ROOM = "https://tryhackme.com/room/sakura"
FILES = "https://raw.githubusercontent.com/OsintDojo/public/"
LETTER = FILES + "3f178408909bc1aae7ea2f51126984a8813b0901/sakurapwnedletter.svg"
MESSAGE = FILES + "main/taunt.png"


def plate(key: str) -> bytes:
    """Original schematic of an SVG document or a message with redacted text."""
    if key == "timeline":
        return Path(__file__).with_name("sakura-dates.png").read_bytes()

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data)))

    paper = bytearray(bytes.fromhex("19212b") * 600 * 300)

    def rect(x, y, w, h, color="e3bc79"):
        for line in range(y, y+h):
            start = (line*600+x)*3
            paper[start:start+w*3] = bytes.fromhex(color)*w

    for x in (16, 580):
        rect(x, 16, 4, 268)
    for y in (16, 280):
        rect(16, y, 568, 4)
    if key == "tip-off":
        rect(160, 48, 280, 204, "ece2cc")
        for i in range(32):
            rect(210+i, 148-i, 12, 6, "293644")
            rect(210+i, 148+i, 12, 6, "293644")
            rect(372-i, 148-i, 12, 6, "293644")
            rect(372-i, 148+i, 12, 6, "293644")
        for i in range(88):
            rect(314-i//3, 106+i, 10, 2, "906533")
    else:
        rect(80, 60, 440, 150, "344659")
        for i in range(40):
            rect(118, 210+i, 42-i, 1, "344659")
        rect(105, 80, 48, 48)
        for i, width in enumerate((165, 295, 216)):
            rect(177, 87+i*40, width, 15, "12191f")
    rows = b"".join(bytes(1)+paper[i:i+1800] for i in range(0, len(paper), 1800))
    return (bytes.fromhex("89504e470d0a1a0a") +
            chunk(b"IHDR", struct.pack(">IIBBBBB", 600, 300, 8, 2, 0, 0, 0)) +
            chunk(b"IDAT", zlib.compress(rows)) + chunk(b"IEND", b""))


WRITEUP = "https://medium.com/@leventd/tryhackme-sakura-room-ctf-write-up-47994b800e64"


def exercise(images):
    """Completed, scoped analysis. Identifiers and location solutions are intentionally omitted."""
    records, edges = [], []

    def add(key, kind, title, text, x, y, task, notes, parent=None, **fields):
        url = fields.pop("url", ROOM)
        source = f"OSINT Dojo / TryHackMe Sakura Room / Task {task}"
        if url == WRITEUP:
            source = f"Levent Durdal\u0131 / Medium / Sakura Room write-up / Task {task}"
        annotation = kind in ("note", "image", "statement")
        if annotation:
            source = "Bayyinah analysis / " + source
        records.append(dict(id=key, kind=kind, title=title, text=text, x=x, y=y, notes=notes,
                            parent=parent, source=source, url=url,
                            status=fields.pop("status", "Inconclusive" if annotation else "Verified"),
                            reason=fields.pop("reason", "Analyst interpretation only." if annotation else
                                              "Checked against the cited publication. Verification covers its contents only."),
                            **fields))

    def link(a, b, label, kind="related", description=""):
        edges.append(dict(id=a+"-"+b, source=a, target=b, kind=kind, label=label, description=description))

    chapters = [
        ("tip", "01 / Initial image", "The incident narrative begins with an image. Its filename provides the first check.",
         "Start with the Task 2 reference. Separate the file extension from the identity of the person who made it.", 2),
        ("recon", "02 / Identity clues", "An alias links stages of the exercise. An alias alone cannot establish identity.",
         "Compare the official warning about false matches with the secondary account.", 3),
        ("history", "03 / Dated records", "The write-up connects the payment question to Ethermine. Review the two dates separately.",
         "Open Timeline to distinguish the date posed in the exercise from the date of publication.", 4),
        ("taunt", "04 / Message", "The room introduces a message screenshot. Its attribution comes from the scenario.",
         "The original message is referenced only. Account and network identifiers are excluded.", 5),
        ("home", "05 / Photo evidence", "Travel images provide context. They cannot establish current residence here.",
         "The review ends before any search for a person, account or location.", 6),
        ("review", "06 / Conclusions", "Compare the supported findings with the disputed claim. Open Report for the full record.",
         "Follow supporting and conflicting links in Graph. Scores describe the stated claims, not a person.", 6),
    ]
    for i, (key, title, text, notes, task) in enumerate(chapters):
        add(key, "note", title, text, (i % 3)*430, (i//3)*285, task, notes,
            width=290, height=190, status="Verified", reason="Guide to the reviewed sources and findings below.")
    link("tip", "recon", "Alias clue")
    link("recon", "history", "History")
    link("tip", "taunt", "Second image")
    link("taunt", "home", "Photo clues")
    link("history", "review", "Date check")
    link("home", "review", "Limits")

    for i, (parent, task, filename, url, caption) in enumerate([
        ("tip", 2, "sakurapwnedletter.svg", LETTER, "SVG file reference"),
        ("taunt", 5, "taunt.png", MESSAGE, "Message screenshot reference")
    ], 1):
        key = "tip-off" if i == 1 else "taunt"
        add(parent+"-ref", "website", filename, f"Task {task} links this image. The URL identifies the source file.",
            0, 0, task, "The filename is observable in the link. Original bytes and any embedded identifiers are excluded.",
            parent, url=url, category="Technical")
        add(parent+"-diagram", "image", caption, "A Bayyinah illustration of the cited artifact type.",
            470, 0, task, "The attachment hash identifies this illustration only. Compare the adjacent file reference.",
            parent, category="POC", file=images[key], height=264, width=320, url=url,
            status="Verified", reason="Original teaching illustration, checked against the file type in the source link.",
            poc=dict(title=caption, context=f"Task {task} / {filename}. Bayyinah diagram, not the original image. "
                     "Only the linked file type is illustrated. Source: "+url, order=i))
        link(parent+"-ref", parent+"-diagram", "Illustrated by")
    add("alias", "website", "Alias comparison", "The room uses the image clue to introduce a platform comparison.", 0, 0, 3,
        "The task warns about false positives. A matching label is a lead, not an attribution.", "recon")
    add("identity", "note", "Independence check", "The write-up follows the room's lead. It is a walkthrough of the same scenario.",
        465, 0, 3, "Do not count two accounts of one staged event as independent witnesses.", "recon", url=WRITEUP)
    link("alias", "identity", "Compare sources")
    link("tip-ref", "alias", "Initial clue")
    add("versions", "website", "Revision history", "The prompt differentiates the current repository from previous versions.",
        0, 0, 4, "This review used published descriptions only. No repository or wallet was queried.", "history")
    add("date", "event", "Payment question / UTC", "Task 4 specifies 23 January 2021 for the payment question.",
        465, 0, 4, "This date is part of the exercise. No transaction was independently verified.", "history", event="2021-01-23")
    add("article", "document", "Published walkthrough", "The author identifies Ethermine in the answer for the dated payment question.",
        465, 275, 4, "Publication occurred later. The author's answer is a secondary-source claim.", "history",
        url=WRITEUP, published="2022-02-15")
    add("dates", "image", "Dates in context", "Source comparison of the room prompt and publication.",
        0, 275, 4, "Original chart based on the adjacent event and article. The line denotes sequence only.",
        "history", category="POC", file=images["timeline"], width=310, height=245, status="Verified",
        reason="Both dates were checked against the cited publications.",
        poc=dict(title="Two dates, two different claims", order=3,
                 context="Bayyinah source comparison. Task 4 gives the question date. The publication date belongs to the Medium write-up."))
    link("article", "dates", "Publication", "supports")
    link("versions", "date", "Task context")
    link("date", "article", "Answered later")
    add("photos", "website", "Photo sequence", "The final task combines travel photographs with earlier clues.", 0, 0, 6,
        "The room asks for location inferences. None are needed for this evidence review.", "home")
    add("limits", "note", "Attribution boundary", "A shared image alone does not establish its creator or present residence.", 465, 0, 6,
        "Locations and personal identifiers are deliberately withheld.", "home")
    link("photos", "limits", "Inference limit")
    link("taunt-ref", "photos", "Prompt sequence")
    add("format", "statement", "SVG link confirmed", "The initial image link ends in .svg.", 0, 0, 2,
        "This finding concerns the source URL only.", "review", finding=True, status="Verified",
        reason="Directly observable in the Task 2 link.",
        confidence=dict(score=98, reason="The published URL gives the suffix explicitly. Original bytes were not authenticated."))
    add("payment", "statement", "Reported pool", "The walkthrough names Ethermine for the date specified by the room.", 465, 0, 4,
        "The claim is about what the author reported, not actual ownership or payment.", "review",
        finding=True, url=WRITEUP, status="Verified", reason="The dated answer appears in the cited article.",
        confidence=dict(score=87, reason="The date and reported answer align across the two sources. Only the walkthrough names the pool."))
    add("origin", "statement", "Disputed attribution", "Claim under review: the two image links prove common authorship.", 0, 275, 5,
        "Reject this inference. The scenario links the images, but the author cannot be authenticated from those references.", "review",
        finding=True, status="Disputed", reason="A scenario assertion does not resolve authorship.",
        confidence=dict(score=10, reason="No independently authenticated author information supports this claim."))
    add("residence", "note", "Location excluded", "No location or personal identity was assessed.", 465, 275, 6,
        "This is a scope decision, not a finding or a negative search result.", "review")
    link("format", "payment", "Source checks")
    link("format", "origin", "Proof limit")
    link("origin", "residence", "Scope limit")
    link("tip-ref", "format", "File suffix", "supports")
    link("date", "payment", "Date matches", "supports")
    link("article", "payment", "Published answer", "supports")
    link("identity", "origin", "Identity caveat", "conflicts", "The narrative is not independent proof of authorship.")
    link("taunt-ref", "origin", "Claim reviewed")
    link("limits", "residence", "Scope", "supports")
    for chapter, source in (("tip", "tip-ref"), ("recon", "alias"), ("history", "date"),
                            ("taunt", "taunt-ref"), ("home", "photos"), ("review", "format")):
        link(chapter, source, "Reviewed source")

    return dict(title="Sakura \u2014 Demonstration Investigation", revision=0, cards=records, links=edges,
                annotations=[dict(id="guide", x=0, y=-103, width=1150, height=85, align="center", size=26,
                                  text="Click a card to focus. Double-click to explore its submap."),
                             dict(id="route", x=0, y=500, width=1150, height=76, align="center", size=19,
                                  text="Follow 01 to 06. Use the breadcrumb to return. Graph connects the desks. Report brings the findings together.")],
                objective="Determine which claims the Sakura Room materials support without identifying or locating anyone.",
                report=dict(investigator="Bayyinah / Demonstration desk", reference="SAKURA-01", classification="Sanitized example",
                            summary="The initial image reference has an SVG extension. A later walkthrough names Ethermine for the room's dated question. Neither source independently establishes authorship or confirms a payment."),
                conclusion="Accept the file extension and the published answer within their stated limits. Reject attribution from the two image references alone. The review is complete within the published-material scope.")
