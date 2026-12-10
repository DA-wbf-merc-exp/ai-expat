"""A small, polite HTTP client.

* identifies itself as a bot
* obeys robots.txt
* waits between requests to the same site
* retries briefly on temporary errors
"""
from __future__ import annotations

import gzip
import json
import time
import urllib.error
import urllib.parse
import urllib.request
import urllib.robotparser
import zlib


class FetchError(Exception):
    pass


class RobotsDisallowed(FetchError):
    pass


class Http:
    def __init__(self, site_url: str = "", delay: float = 1.0, timeout: int = 40):
        contact = f"; +{site_url}" if site_url else ""
        self.user_agent = f"Mozilla/5.0 (compatible; AIExpatBot/1.0{contact})"
        self.delay = delay
        self.timeout = timeout
        self._last: dict[str, float] = {}
        self._robots: dict[str, urllib.robotparser.RobotFileParser | None] = {}
        self.requests = 0

    # -- robots.txt ---------------------------------------------------------

    def _robots_for(self, url: str):
        parts = urllib.parse.urlsplit(url)
        origin = f"{parts.scheme}://{parts.netloc}"
        if origin not in self._robots:
            parser = None
            try:
                body = self._raw(origin + "/robots.txt", check_robots=False, retries=0)
                # Sites without a robots.txt often answer with an HTML page.
                if "<html" not in body[:500].lower():
                    parser = urllib.robotparser.RobotFileParser()
                    parser.parse(body.splitlines())
            except FetchError:
                parser = None
            self._robots[origin] = parser
        return self._robots[origin]

    def allowed(self, url: str) -> bool:
        parser = self._robots_for(url)
        return True if parser is None else parser.can_fetch(self.user_agent, url)

    # -- requests -----------------------------------------------------------

    def _wait(self, host: str):
        last = self._last.get(host)
        if last is not None:
            pause = self.delay - (time.monotonic() - last)
            if pause > 0:
                time.sleep(pause)
        self._last[host] = time.monotonic()

    def _raw(self, url: str, data: bytes | None = None, headers: dict | None = None,
             check_robots: bool = True, retries: int = 2) -> str:
        if check_robots and not self.allowed(url):
            raise RobotsDisallowed(f"robots.txt does not allow {url}")
        host = urllib.parse.urlsplit(url).netloc
        base_headers = {
            "User-Agent": self.user_agent,
            "Accept": "text/html,application/json;q=0.9,*/*;q=0.8",
            "Accept-Encoding": "gzip, deflate",
            "Accept-Language": "en",
        }
        base_headers.update(headers or {})
        last_error: Exception | None = None
        for attempt in range(retries + 1):
            self._wait(host)
            self.requests += 1
            request = urllib.request.Request(url, data=data, headers=base_headers,
                                             method="POST" if data is not None else "GET")
            try:
                with urllib.request.urlopen(request, timeout=self.timeout) as response:
                    body = response.read()
                    encoding = (response.headers.get("Content-Encoding") or "").lower()
                    if encoding == "gzip":
                        body = gzip.decompress(body)
                    elif encoding == "deflate":
                        try:
                            body = zlib.decompress(body)
                        except zlib.error:
                            body = zlib.decompress(body, -zlib.MAX_WBITS)
                    charset = response.headers.get_content_charset() or "utf-8"
                    return body.decode(charset, errors="replace")
            except urllib.error.HTTPError as error:
                last_error = FetchError(f"HTTP {error.code} for {url}")
                if error.code not in (408, 425, 429, 500, 502, 503, 504):
                    break
            except (urllib.error.URLError, TimeoutError, ConnectionError, OSError) as error:
                last_error = FetchError(f"{type(error).__name__} for {url}: {error}")
            time.sleep(2.0 * (attempt + 1))
        raise last_error or FetchError(f"Failed to fetch {url}")

    def get(self, url: str, headers: dict | None = None) -> str:
        return self._raw(url, headers=headers)

    def get_json(self, url: str, headers: dict | None = None):
        merged = {"Accept": "application/json"}
        merged.update(headers or {})
        return self._parse(self._raw(url, headers=merged), url)

    def post_json(self, url: str, payload, headers: dict | None = None):
        merged = {"Accept": "application/json", "Content-Type": "application/json"}
        merged.update(headers or {})
        body = json.dumps(payload).encode("utf-8")
        return self._parse(self._raw(url, data=body, headers=merged), url)

    @staticmethod
    def _parse(text: str, url: str):
        try:
            return json.loads(text)
        except json.JSONDecodeError as error:
            raise FetchError(f"Expected JSON from {url}: {error}") from error
