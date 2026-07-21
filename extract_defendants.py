"""For each docket, pull structured party data (defendants) and build a link
to the complaint — or, if the complaint PDF isn't in RECAP's archive, a
clearly-labeled fallback link to the docket page instead.
"""

# Confirmed against a live /docket-entries/ response (2026-07-21): RECAP PDFs
# are served from this storage subdomain, e.g. filepath_local
# "recap/gov.uscourts.ded.93843/gov.uscourts.ded.93843.1.0.pdf" resolves at
# RECAP_STORAGE_BASE_URL + that path and returns the actual PDF.
RECAP_STORAGE_BASE_URL = "https://storage.courtlistener.com/"
COURTLISTENER_BASE_URL = "https://www.courtlistener.com"

# Substrings that, if present, mean "definitely a company" regardless of the
# name-shape heuristic below.
_COMPANY_MARKERS = (
    "inc", "llc", "corp", "co.", "co,", "company", "ltd", "llp", " lp",
    "technologies", "technology", "systems", "solutions", "group", "holdings",
    "labs", "laboratory", "laboratories", "pharma", "pharmaceutical",
    "pharmaceuticals", "industries", "enterprises", "partners", "plc", "gmbh",
    "trust", "bank", "biosciences", "robotics", "analytics", "dynamics",
    "aerospace", "materials", "optics", "networks", "software", "capital",
    "ventures", "media", "energy", "manufacturing", "university",
)


def _looks_like_individual(name):
    """Heuristic only — per spec, skip individual/pro se defendants unless
    clearly a company name. False positives/negatives are possible for
    unusual company names or unusual person names."""
    lowered = name.lower()
    if any(marker in lowered for marker in _COMPANY_MARKERS):
        return False
    tokens = [t for t in name.replace(",", "").split() if t]
    if not (2 <= len(tokens) <= 4):
        return False
    for token in tokens:
        core = token.strip(".")
        if not core.isalpha():
            return False
        if core.isupper() and len(core) > 1:
            return False  # reads like an acronym/abbreviation, not a person's name
    return True


def get_defendants(client, docket_id):
    parties = client.get_all_pages("/parties/", params={"docket": docket_id})
    defendants = []
    for party in parties:
        party_type_names = [pt.get("name") for pt in party.get("party_types", [])]
        if "Defendant" not in party_type_names:
            continue
        name = (party.get("name") or "").strip()
        if not name or _looks_like_individual(name):
            continue
        defendants.append(name)
    return defendants


def get_complaint_link(client, docket_id, absolute_url):
    entries = client.get_all_pages(
        "/docket-entries/", params={"docket": docket_id, "order_by": "date_filed"}
    )
    # Confirmed live: multiple entries commonly share the same date_filed (the
    # day the case opened), so order_by=date_filed alone does not put entry
    # #1 first — the API's tie-break order can put e.g. "Summons Issued"
    # ahead of the complaint. Pick the lowest entry_number explicitly instead
    # of trusting API order; entries with no entry_number sort last.
    numbered_entries = [e for e in entries if e.get("entry_number") is not None]
    first_entry = min(numbered_entries, key=lambda e: e["entry_number"], default=None)
    if first_entry:
        for doc in first_entry.get("recap_documents", []):
            if doc.get("is_available") and doc.get("filepath_local"):
                return {
                    "url": RECAP_STORAGE_BASE_URL + doc["filepath_local"].lstrip("/"),
                    "label": "complaint PDF",
                }
    return {
        "url": (COURTLISTENER_BASE_URL + absolute_url) if absolute_url else None,
        "label": "docket page",
    }


def extract_case(client, filing):
    """Returns a case dict, or None if the docket has no company defendants
    (individual-only or pro se defendants are excluded per spec)."""
    docket_id = filing["docket_id"]
    raw = filing["raw"]
    docket = client.get(f"/dockets/{docket_id}/")

    defendants = get_defendants(client, docket_id)
    if not defendants:
        return None

    complaint = get_complaint_link(client, docket_id, docket.get("absolute_url"))

    return {
        "docket_id": docket_id,
        "case_name": docket.get("case_name") or raw.get("caseName"),
        "court": docket.get("court_id") or raw.get("court"),
        "filed_date": docket.get("date_filed") or raw.get("dateFiled"),
        "case_type": filing["case_type"],
        "cause": docket.get("cause", ""),
        "nature_of_suit": docket.get("nature_of_suit", ""),
        "defendants": defendants,
        "complaint_link": complaint["url"],
        "complaint_link_label": complaint["label"],
    }
