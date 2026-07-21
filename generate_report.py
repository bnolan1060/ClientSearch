"""Write reports/YYYY-MM-DD_matches.csv summarizing every match (high and
medium confidence) surfaced in a run.
"""
import csv
from pathlib import Path

DEFAULT_REPORTS_DIR = Path("reports")

FIELDS = [
    "Case Name",
    "Court",
    "Filing Date",
    "Case Type",
    "Defendant",
    "Complaint/Docket Link",
    "Matched Contact",
    "Contact Position",
    "Match Confidence",
    "Draft Email Path",
]


def write_report(matches, run_date, draft_paths, out_dir=DEFAULT_REPORTS_DIR):
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{run_date}_matches.csv"
    with open(path, "w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=FIELDS)
        writer.writeheader()
        for match in matches:
            key = (match["docket_id"], match["matched_company"])
            writer.writerow(
                {
                    "Case Name": match.get("case_name", ""),
                    "Court": match.get("court", ""),
                    "Filing Date": match.get("filed_date", ""),
                    "Case Type": match.get("case_type", ""),
                    "Defendant": match.get("defendant", ""),
                    "Complaint/Docket Link": match.get("complaint_link", ""),
                    "Matched Contact": match.get("contact_name", ""),
                    "Contact Position": match.get("contact_position", ""),
                    "Match Confidence": match.get("confidence", ""),
                    "Draft Email Path": draft_paths.get(key, ""),
                }
            )
    return str(path)
