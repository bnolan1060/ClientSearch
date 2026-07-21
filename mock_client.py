"""Fixture-backed stand-in for CourtListenerClient, used only for `--mock`
offline demo runs (e.g. this project was built in a sandbox with no network
route to courtlistener.com). Response shapes mirror CourtListener's
documented v4 schema — confirm field names against real output via
test_api.py before trusting them for a live run; do not treat sample_run/
output as real litigation data.
"""
import json
from pathlib import Path

FIXTURES_DIR = Path(__file__).parent / "sample_data"


class MockCourtListenerClient:
    def get(self, path, params=None):
        params = params or {}
        if path == "/search/":
            query = (params.get("q") or "").lower()
            fname = "search_trade_secret.json" if "trade secret" in query else "search_patent.json"
            return self._load(fname)
        if path.startswith("/dockets/"):
            docket_id = path.strip("/").split("/")[1]
            return self._load(f"docket_{docket_id}.json")
        if path == "/parties/":
            docket_id = str(params["docket"])
            return self._load(f"parties_{docket_id}.json")
        if path == "/docket-entries/":
            docket_id = str(params["docket"])
            return self._load(f"docket_entries_{docket_id}.json")
        raise ValueError(f"MockCourtListenerClient has no fixture route for {path!r}")

    def get_all_pages(self, path, params=None, max_pages=10):
        return self.get(path, params).get("results", [])

    def _load(self, fname):
        with open(FIXTURES_DIR / fname) as f:
            return json.load(f)
