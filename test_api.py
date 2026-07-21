#!/usr/bin/env python3
"""Validate live CourtListener v4 API behavior before building the pipeline on top of it.

Run manually, once, before trusting any of the other scripts:

    python test_api.py

Prints raw JSON for a /search/ query, a chained /dockets/ lookup, and a
chained /parties/ lookup. Read the output and confirm the field names this
project assumes (docket_id, case_name, court_id, date_filed, cause,
nature_of_suit, absolute_url, party_types[].name, ...) actually match — if
CourtListener has changed something since this was written, fix the
extraction code in fetch_filings.py / extract_defendants.py accordingly.
"""
import json
import sys
from datetime import date, timedelta

from dotenv import load_dotenv

from courtlistener_client import CourtListenerClient

load_dotenv()


def dump(label, data):
    print(f"\n===== {label} =====")
    print(json.dumps(data, indent=2)[:4000])


def main():
    client = CourtListenerClient()

    # 1. /search/?type=r with filed_after — also gives us a real docket ID
    #    to chain the other two calls off of.
    filed_after = (date.today() - timedelta(days=30)).isoformat()
    search = client.get(
        "/search/",
        params={
            "type": "r",
            "q": "patent",
            "filed_after": filed_after,
            "order_by": "score desc",
        },
    )
    dump("GET /search/?type=r&q=patent&filed_after=" + filed_after, search)

    results = search.get("results", [])
    if not results:
        print(
            "\nNo search results returned — cannot chain the /dockets/ and "
            "/parties/ calls below. Check the query params and your API key."
        )
        sys.exit(0)

    first = results[0]
    docket_id = first.get("docket_id") or first.get("id")
    print(f"\nUsing docket_id={docket_id!r} from the first search result for chained lookups.")
    print(f"Result keys available: {sorted(first.keys())}")

    if docket_id is None:
        print("Could not find a docket id field on the search result — inspect the keys above.")
        sys.exit(0)

    # 2. /dockets/ lookup
    docket = client.get(f"/dockets/{docket_id}/")
    dump(f"GET /dockets/{docket_id}/", docket)
    print(f"Docket keys available: {sorted(docket.keys())}")

    # 3. /parties/ filtered by that docket
    parties = client.get("/parties/", params={"docket": docket_id})
    dump(f"GET /parties/?docket={docket_id}", parties)


if __name__ == "__main__":
    main()
