"""Generate draft outreach .txt files for high-confidence matches.

Draft only — this module never sends anything. Body content is pulled from
the docket's own fields (case name, cause, filing date, court, complaint
link), never fabricated, and never states or implies a legal conclusion.
"""
import re
from pathlib import Path

from config import CONTACT_INFO

DEFAULT_DRAFTS_DIR = Path("drafts")


def _slugify(text):
    return re.sub(r"[^a-zA-Z0-9]+", "_", text).strip("_").lower()


def build_subject(match):
    return f"Re: {match['case_name']} — recently filed {match['case_type'].lower()} litigation"


def build_body(match):
    cause = match.get("cause") or "the allegations described in the complaint"
    filed_date = match.get("filed_date") or "an unspecified date"
    court = match.get("court") or "an unspecified court"
    first_name = (match.get("contact_name") or "").split(" ")[0] or "there"

    lines = [
        f"Hi {first_name},",
        "",
        f"Flagging that {match['defendant']} was named as a defendant in "
        f"{match['case_name']}, filed {filed_date} in {court}. The docket lists the "
        f"cause of action as: {cause}.",
        "",
        f"You can review the {match['complaint_link_label']} here: {match['complaint_link']}",
        "",
        "Happy to discuss if useful.",
        "",
        "Best,",
        CONTACT_INFO.get("name", ""),
        CONTACT_INFO.get("title", ""),
        CONTACT_INFO.get("firm", ""),
        CONTACT_INFO.get("phone", ""),
        CONTACT_INFO.get("email", ""),
    ]
    return "\n".join(lines)


def write_draft(match, out_dir=DEFAULT_DRAFTS_DIR):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    fname = f"{match['docket_id']}_{_slugify(match['matched_company'])}.txt"
    path = out_dir / fname
    with open(path, "w") as f:
        f.write(f"Subject: {build_subject(match)}\n\n{build_body(match)}\n")
    return str(path)


def write_drafts(high_confidence_matches, out_dir=DEFAULT_DRAFTS_DIR):
    """Returns {(docket_id, matched_company): draft_path}."""
    paths = {}
    for match in high_confidence_matches:
        key = (match["docket_id"], match["matched_company"])
        paths[key] = write_draft(match, out_dir)
    return paths
