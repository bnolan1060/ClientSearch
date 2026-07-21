"""Query CourtListener /search/?type=r for newly filed patent and trade
secret litigation.

Trade secret cases have no clean nature-of-suit code in federal court data,
so that half of the query is a keyword heuristic ("trade secret" / DTSA /
the 18 U.S.C. 1836 citation) — it will have false positives and false
negatives. See README for the full caveat.
"""

PATENT_QUERY = 'nature of suit patent OR "patent infringement"'
TRADE_SECRET_QUERY = '"trade secret" OR DTSA OR "1836"'


def _search(client, query, filed_after, filed_before=None, max_pages=5):
    params = {
        "type": "r",
        "q": query,
        "filed_after": filed_after,
        "order_by": "dateFiled desc",
    }
    if filed_before:
        params["filed_before"] = filed_before
    return client.get_all_pages("/search/", params=params, max_pages=max_pages)


def fetch_new_filings(client, since_date, seen_docket_ids):
    """Returns a list of {"docket_id", "case_type", "raw"} dicts for filings
    not already present in seen_docket_ids. Dedupes hits that match both the
    patent and trade-secret queries."""
    filed_after = since_date.isoformat() if hasattr(since_date, "isoformat") else since_date

    tagged = [(hit, "Patent") for hit in _search(client, PATENT_QUERY, filed_after)]
    tagged += [(hit, "Trade Secret") for hit in _search(client, TRADE_SECRET_QUERY, filed_after)]

    filings = []
    docket_ids_in_batch = set()
    for hit, case_type in tagged:
        docket_id = hit.get("docket_id") or hit.get("id")
        if docket_id is None:
            continue
        if docket_id in seen_docket_ids or docket_id in docket_ids_in_batch:
            continue
        docket_ids_in_batch.add(docket_id)
        filings.append({"docket_id": docket_id, "case_type": case_type, "raw": hit})
    return filings
