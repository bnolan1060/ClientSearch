"""Thin authenticated client for the CourtListener v4 REST API.

Every request must carry `Authorization: Token <key>` — anonymous requests
return 401. Field names used elsewhere in this project were taken from
CourtListener's published v4 docs and confirmed against a live run; run
test_api.py against the live API and adjust extraction code if actual
responses differ (the docs are not always exactly right).

Confirmed live (2026-07-21): the free-tier API rate-limits (429) once a run
makes enough requests in a short window — a single case costs 3 detail calls
(/dockets/, /parties/, /docket-entries/) on top of the search queries, so a
day with dozens of new filings can trip it. get() retries 429s with backoff
(honoring Retry-After when the server sends one) rather than failing the
whole run over a transient rate limit.
"""
import logging
import os
import time

import requests

BASE_URL = "https://www.courtlistener.com/api/rest/v4"

MAX_RETRIES = 5
BACKOFF_BASE_SECONDS = 2

logger = logging.getLogger(__name__)


class CourtListenerClient:
    def __init__(self, api_key=None, session=None):
        self.api_key = api_key or os.environ["COURTLISTENER_API_KEY"]
        self.session = session or requests.Session()
        self.session.headers.update({"Authorization": f"Token {self.api_key}"})

    def get(self, path, params=None):
        url = path if path.startswith("http") else f"{BASE_URL}{path}"
        for attempt in range(MAX_RETRIES + 1):
            resp = self.session.get(url, params=params, timeout=30)
            if resp.status_code == 429 and attempt < MAX_RETRIES:
                wait = self._retry_delay(resp, attempt)
                logger.warning(f"429 from CourtListener on {url}; retrying in {wait:.1f}s")
                time.sleep(wait)
                continue
            resp.raise_for_status()
            return resp.json()

    @staticmethod
    def _retry_delay(resp, attempt):
        retry_after = resp.headers.get("Retry-After")
        if retry_after:
            try:
                return float(retry_after)
            except ValueError:
                pass
        return BACKOFF_BASE_SECONDS * (2**attempt)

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
