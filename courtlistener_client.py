"""Thin authenticated client for the CourtListener v4 REST API.

Every request must carry `Authorization: Token <key>` — anonymous requests
return 401. Field names used elsewhere in this project were taken from
CourtListener's published v4 docs; run test_api.py against the live API and
adjust extraction code if actual responses differ (the docs are not always
exactly right).
"""
import os

import requests

BASE_URL = "https://www.courtlistener.com/api/rest/v4"


class CourtListenerClient:
    def __init__(self, api_key=None, session=None):
        self.api_key = api_key or os.environ["COURTLISTENER_API_KEY"]
        self.session = session or requests.Session()
        self.session.headers.update({"Authorization": f"Token {self.api_key}"})

    def get(self, path, params=None):
        url = path if path.startswith("http") else f"{BASE_URL}{path}"
        resp = self.session.get(url, params=params, timeout=30)
        resp.raise_for_status()
        return resp.json()

    def get_all_pages(self, path, params=None, max_pages=10):
        """Follow the `next` cursor until exhausted or max_pages is hit."""
        results = []
        next_url, next_params = path, params
        for _ in range(max_pages):
            if not next_url:
                break
            data = self.get(next_url, params=next_params)
            results.extend(data.get("results", []))
            next_url = data.get("next")
            next_params = None  # `next` is already a fully-qualified URL with params baked in
        return results
