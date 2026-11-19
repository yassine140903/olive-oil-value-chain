"""Comtrade API client: subscription key, 5 s throttle, explicit timeout, retries, cap check (D5, D10).

The key is read from `.env` and sent in a request header. It is never printed, logged or stored in the
manifest. Error messages built here only contain the exception type, never the request headers.
"""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from pathlib import Path

import httpx
from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_URL = "https://comtradeapi.un.org/data/v1/get/C/A/HS"   # C = goods, A = annual, HS = as reported (D3)
REPORTERS_URL = "https://comtradeapi.un.org/files/v1/app/reference/Reporters.json"   # public, no key (D5)

THROTTLE_SECONDS = 5.0            # D10
TIMEOUT = httpx.Timeout(120.0, connect=15.0)   # plus (full breakdown) pulls are slow (D6); never wait forever
ATTEMPTS = 3                      # D5.3
BACKOFF_SECONDS = 15.0            # wait 15 s, then 30 s between attempts
# Review fix 7: 500 calls/day free quota (D4) minus a margin. The counter is per run (per client), not per day.
REQUEST_LIMIT_PER_RUN = 450


class FatalApiError(RuntimeError):
    """The run cannot continue (bad key, quota exhausted). Stop instead of burning more calls."""


@dataclass
class CallResult:
    """What came back from one call, after retries."""
    ok: bool                      # D5.3: HTTP 200, body parses, `error` empty, `data` is a list
    status: int | None            # last HTTP status, None if no response at all
    attempts: int
    body: bytes | None = None     # the response exactly as received (only when ok)
    data: list | None = None
    count: int | None = None
    at_cap: bool = False          # D5.2: row count reached maxRecords, so the answer is probably truncated
    error: str = ""               # short reason when not ok; never contains the key


def load_api_key() -> str:
    """Read the subscription key from .env. Accepts COMTRADE_API_KEY or the `primary_api_key` name in use."""
    load_dotenv(PROJECT_ROOT / ".env")
    for name in ("COMTRADE_API_KEY", "primary_api_key", "PRIMARY_API_KEY"):
        key = os.getenv(name)
        if key:
            return key.strip()
    raise FatalApiError("no subscription key found in .env (expected COMTRADE_API_KEY or primary_api_key)")


class ComtradeClient:
    def __init__(self, api_key: str | None = None, throttle: float = THROTTLE_SECONDS, backoff: float = BACKOFF_SECONDS,
                 request_limit: int = REQUEST_LIMIT_PER_RUN):
        self._key = api_key if api_key is not None else load_api_key()
        self._throttle = throttle
        self._backoff = backoff
        self._request_limit = request_limit
        self.requests_sent = 0                 # every HTTP request of this run: data calls, retries, reference downloads
        self._last_call = 0.0
        self._http = httpx.Client(timeout=TIMEOUT)

    def close(self) -> None:
        self._http.close()

    def _wait_turn(self) -> None:
        """Keep at least `throttle` seconds between two requests."""
        wait = self._last_call + self._throttle - time.monotonic()
        if wait > 0:
            time.sleep(wait)
        self._last_call = time.monotonic()

    def _send(self, url: str, params: dict | None, with_key: bool):
        """One throttled HTTP GET. Returns (response or None, short error text)."""
        if self.requests_sent >= self._request_limit:         # review fix 7: stop before the daily quota is burnt
            raise FatalApiError(f"request limit of {self._request_limit} per run reached "
                                f"(500/day quota minus margin): stopping before sending request {self.requests_sent + 1}")
        self.requests_sent += 1
        headers = {"Ocp-Apim-Subscription-Key": self._key} if with_key else {}
        self._wait_turn()
        try:
            return self._http.get(url, params=params, headers=headers), ""
        except httpx.HTTPError as exc:
            return None, type(exc).__name__          # type only: the exception text can echo the URL

    def get(self, params: dict) -> CallResult:
        """Call the data endpoint with up to ATTEMPTS tries (D5.3). The caller has already run the allowlist."""
        max_records = int(params["maxRecords"])
        result = CallResult(ok=False, status=None, attempts=0)
        saw_429 = False                                       # review fix 8: any 429 in any attempt

        for attempt in range(1, ATTEMPTS + 1):
            result.attempts = attempt
            response, error = self._send(DATA_URL, params, with_key=True)
            retry = True

            if response is None:
                result.status, result.error = None, error
            else:
                result.status = response.status_code
                saw_429 = saw_429 or response.status_code == 429
                if response.status_code in (401, 403):
                    raise FatalApiError(f"HTTP {response.status_code}: the subscription key was refused")
                if response.status_code == 200:
                    error = self._read_body(response.content, max_records, result)
                    if not error:
                        return result
                    result.error = error
                else:
                    result.error = f"HTTP {response.status_code}"
                    # 400 is deterministic (bad request): do not waste the 500 calls/day budget on retries.
                    retry = response.status_code in (408, 429) or response.status_code >= 500

            if not retry:
                break
            if attempt < ATTEMPTS:
                time.sleep(self._backoff * attempt)

        # Review fix 8: a 429 is retried (it can be a passing throttle), but if the call still failed, stop the run.
        if saw_429:
            raise FatalApiError("HTTP 429 seen and the call still failed: daily quota or rate limit reached, "
                                "stopping the run")
        return result

    @staticmethod
    def _read_body(body: bytes, max_records: int, result: CallResult) -> str:
        """Fill `result` from a 200 response. Returns an error text, or '' if the body is acceptable (D5.3)."""
        try:
            parsed = json.loads(body)
        except ValueError:
            return "body is not valid JSON"
        if not isinstance(parsed, dict) or not isinstance(parsed.get("data"), list):
            return "no `data` array in the response"
        if parsed.get("error"):
            return f"API error field: {str(parsed['error'])[:200]}"
        result.ok = True
        result.body = body
        result.data = parsed["data"]
        result.count = parsed.get("count", len(parsed["data"]))
        result.at_cap = len(result.data) >= max_records or (result.count or 0) >= max_records
        return ""

    def get_reference(self, url: str = REPORTERS_URL) -> bytes:
        """Download a public reference file (no key). Same retries as data calls."""
        for attempt in range(1, ATTEMPTS + 1):
            response, _ = self._send(url, None, with_key=False)
            if response is not None and response.status_code == 200:
                return response.content
            if attempt < ATTEMPTS:
                time.sleep(self._backoff * attempt)
        raise FatalApiError(f"could not download {url}")


def parse_reporters(raw: bytes) -> set[int]:
    """Reporter codes from the reference file: real countries only (no 'all' entry, no groups).

    The exact layout of Reporters.json has not been checked against a live download; this accepts the usual
    `{"results": [{"id": 4, "text": ..., "isGroup": false}, ...]}` shape and also `reporterCode`.
    """
    parsed = json.loads(raw)
    entries = parsed["results"] if isinstance(parsed, dict) else parsed
    codes = set()
    for entry in entries:
        code = entry.get("reporterCode", entry.get("id"))
        if entry.get("isGroup") or not str(code).isdigit():
            continue
        codes.add(int(code))
    if not codes:
        raise FatalApiError("reporter reference list parsed to zero codes: layout changed?")
    return codes
