"""Query CourtListener /search/?type=r for newly filed patent and trade
secret litigation, filtered to exact Nature-of-Suit (NOS) codes rather than
a full-text keyword search.

Confirmed live (2026-07-21) against the real API: /search/?type=r accepts a
`nature_of_suit` filter param that matches the docket's official NOS code
directly (e.g. nature_of_suit=880 returns only "880 Defend Trade Secrets Act
(of 2016)" cases) — this is a real category filter, not a keyword heuristic.
It replaces the earlier full-text `q` search, which pulled in a lot of
unrelated noise (any hit merely mentioning "patent" or "trade secret") and
multiplied the number of downstream per-docket detail calls, which is what
was driving into CourtListener's rate limit.

Also confirmed live: the API does NOT OR multiple values together for a
repeated `nature_of_suit` param — the last one silently wins. So each code
below is queried separately and the (deduped) results are merged client-side.

NOS codes used, per the federal JS-44 civil cover sheet:
  830 — Patent
  835 — Patent - Abbreviated New Drug Application (ANDA)
  880 — Defend Trade Secrets Act of 2016 (DTSA)
"""

NATURE_OF_SUIT_CODES = {
    "830": "Patent",
    "835": "Patent",
    "880": "Trade Secret",
}


def _search(client, nature_of_suit, filed_after, filed_before=None, max_pages=5):
    params = {
        "type": "r",
        "nature_of_suit": nature_of_suit,
        "filed_after": filed_after,
        "order_by": "dateFiled desc",
    }
    if filed_before:
        params["filed_before"] = filed_before
    return client.get_all_pages("/search/", params=params, max_pages=max_pages)


def fetch_new_filings(client, since_date, seen_docket_ids):
    """Returns a list of {"docket_id", "case_type", "raw"} dicts for filings
    not already present in seen_docket_ids. Dedupes hits that match more than
    one NOS code query (shouldn't normally happen since the codes are
    mutually exclusive, but a docket could in principle carry more than one
    NOS over its life)."""
    filed_after = since_date.isoformat() if hasattr(since_date, "isoformat") else since_date

    tagged = []
    for code, case_type in NATURE_OF_SUIT_CODES.items():
        for hit in _search(client, code, filed_after):
            tagged.append((hit, case_type))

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
