"""Fuzzy-match extracted defendant names against the LinkedIn Company column.

Two-tier confidence, per spec:
  score > 90        -> high   (auto-flag, gets a draft email)
  70 <= score <= 90  -> medium (flagged for manual review, no draft)
  score < 70         -> discarded
"""
import pandas as pd
from rapidfuzz import fuzz, process

DEFAULT_CONNECTIONS_PATH = "data/Connections.csv"

HIGH_THRESHOLD = 90
LOW_THRESHOLD = 70


def load_connections(path=DEFAULT_CONNECTIONS_PATH):
    # The real LinkedIn export has 3 non-data rows above the real header
    # (a "Notes:" line, a privacy disclaimer paragraph, a blank line).
    df = pd.read_csv(path, skiprows=3)
    for col in ("First Name", "Last Name", "Company", "Position", "Email Address"):
        if col in df.columns:
            df[col] = df[col].fillna("").astype(str).str.strip()
    df = df[df["Company"] != ""]
    return df


def match_defendant(defendant_name, connections_df, high_threshold=HIGH_THRESHOLD, low_threshold=LOW_THRESHOLD):
    companies = connections_df["Company"].tolist()
    if not companies:
        return []
    scored = process.extract(defendant_name, companies, scorer=fuzz.token_sort_ratio, limit=5)
    matches = []
    for company, score, idx in scored:
        if score < low_threshold:
            continue
        confidence = "high" if score > high_threshold else "medium"
        row = connections_df.iloc[idx]
        matches.append(
            {
                "defendant": defendant_name,
                "matched_company": company,
                "contact_name": f"{row['First Name']} {row['Last Name']}".strip(),
                "contact_position": row.get("Position", ""),
                "contact_email": row.get("Email Address", ""),
                "score": score,
                "confidence": confidence,
            }
        )
    return matches


def match_cases(cases, connections_df, high_threshold=HIGH_THRESHOLD, low_threshold=LOW_THRESHOLD):
    """Returns one flattened dict per (case, defendant, matched contact) —
    each dict carries both the case fields and the match fields."""
    results = []
    for case in cases:
        for defendant in case["defendants"]:
            for match in match_defendant(defendant, connections_df, high_threshold, low_threshold):
                results.append({**case, **match})
    return results
