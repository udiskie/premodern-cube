"""A small polite HTTP client: fixed User-Agent, minimum delay between requests, retries with backoff."""
import random
import threading
import time

import requests

from .config import USER_AGENT


class PoliteSession:
    def __init__(self, delay: float, headers: dict | None = None, retries: int = 4, timeout: float = 60):
        self.session = requests.Session()
        self.session.headers.update({"User-Agent": USER_AGENT, **(headers or {})})
        self.delay = delay
        self.retries = retries
        self.timeout = timeout
        self._last = 0.0
        self._lock = threading.Lock()

    def _throttle(self) -> None:
        with self._lock:
            wait = self.delay - (time.monotonic() - self._last)
            if wait > 0:
                time.sleep(wait)
            self._last = time.monotonic()

    def get(self, url: str, **kwargs) -> requests.Response:
        kwargs.setdefault("timeout", self.timeout)
        for attempt in range(self.retries + 1):
            self._throttle()
            try:
                resp = self.session.get(url, **kwargs)
                if resp.status_code == 429 or resp.status_code >= 500:
                    raise requests.HTTPError(f"HTTP {resp.status_code} for {url}", response=resp)
                resp.raise_for_status()
                return resp
            except (requests.ConnectionError, requests.Timeout, requests.HTTPError) as exc:
                status = getattr(getattr(exc, "response", None), "status_code", None)
                permanent = status is not None and 400 <= status < 500 and status != 429
                if permanent or attempt == self.retries:
                    raise
                backoff = 2 ** attempt + random.random()
                print(f"  ! {exc} — retrying in {backoff:.1f}s")
                time.sleep(backoff)
        raise AssertionError("unreachable")
