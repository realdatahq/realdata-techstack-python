"""Find what any website is built with, through the Real Data Tech Stack API.

Every lookup needs a paid Real Data API key: https://realdatahq.com/tech-stack-api?source=pypi#packs
Standard library only.
"""

import json
import os
import re
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

__version__ = "0.1.0"
__all__ = [
    "Client",
    "RealDataError",
    "Wappalyzer",
    "WebPage",
    "analyze",
    "lookup",
    "parse",
    "usage",
    "PACKS_URL",
]

DEFAULT_BASE_URL = "https://realdatahq.com"
PACKS_URL = "https://realdatahq.com/tech-stack-api?source=pypi#packs"


class RealDataError(Exception):
    def __init__(self, message, status=0, code=None, body=None):
        super().__init__(message)
        self.status = status
        self.code = code
        self.body = body


def _to_url(value):
    s = str(value or "").strip()
    if not s:
        raise RealDataError("A domain or URL is needed", code="bad_input")
    return s if re.match(r"^https?://", s, re.I) else "https://" + s


def _to_domain(value):
    host = urllib.parse.urlsplit(_to_url(value)).hostname or ""
    if not host:
        raise RealDataError("Not a domain or URL: %s" % value, code="bad_input")
    return re.sub(r"^www\.", "", host.lower())


class Client:
    """Real Data Tech Stack API client.

    api_key defaults to the REALDATA_API_KEY environment variable. Calls on one client
    run one at a time (the API answers 429 to a second request in flight on a key),
    and 429 and server errors are retried.
    """

    def __init__(self, api_key=None, base_url=None, timeout=30, max_retries=3):
        self.api_key = (api_key or os.environ.get("REALDATA_API_KEY") or "").strip()
        self.base_url = (base_url or os.environ.get("REALDATA_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.timeout = timeout
        self.max_retries = max_retries
        self._lock = threading.Lock()

    def _require_key(self):
        if not self.api_key:
            raise RealDataError(
                "No Real Data API key. Set REALDATA_API_KEY or pass api_key. "
                "Keys come with a lookup pack: " + PACKS_URL,
                code="missing_api_key",
            )

    def request(self, path, params=None):
        self._require_key()
        query = {k: v for k, v in (params or {}).items() if v not in (None, "")}
        url = self.base_url + path + ("?" + urllib.parse.urlencode(query) if query else "")
        req = urllib.request.Request(
            url,
            headers={
                "x-api-key": self.api_key,
                "accept": "application/json",
                "user-agent": "realdata-techstack-python/" + __version__,
            },
        )
        with self._lock:
            attempt = 0
            while True:
                try:
                    with urllib.request.urlopen(req, timeout=self.timeout) as res:
                        text = res.read().decode("utf-8")
                        return json.loads(text) if text else None
                except urllib.error.HTTPError as e:
                    text = e.read().decode("utf-8", "replace")
                    try:
                        body = json.loads(text) if text else None
                    except ValueError:
                        body = text
                    if (e.code == 429 or e.code >= 500) and attempt < self.max_retries:
                        attempt += 1
                        retry_after = e.headers.get("retry-after") if e.headers else None
                        time.sleep(float(retry_after) if retry_after and retry_after.isdigit() else 0.5 * 2 ** attempt)
                        continue
                    message = "HTTP %d" % e.code
                    code = None
                    if isinstance(body, dict):
                        message = body.get("message") or body.get("error_description") or body.get("error") or message
                        code = body.get("error") if isinstance(body.get("error"), str) else body.get("code")
                    if e.code in (401, 402, 403):
                        message += " Lookup packs: " + PACKS_URL
                    raise RealDataError(message, status=e.code, code=code, body=body)
                except urllib.error.URLError as e:
                    if attempt < self.max_retries:
                        attempt += 1
                        time.sleep(0.5 * 2 ** attempt)
                        continue
                    raise RealDataError("Request failed: %s" % e.reason, code="network_error")

    def lookup(self, domain_or_url):
        """Real Data's own answer for one domain (evidence, dates, email setup, SaaS accounts). 1 lookup."""
        return self.request("/api/v1/techstack", {"domain": _to_domain(domain_or_url)})

    def wappalyzer_lookup(self, urls):
        """Wappalyzer Lookup API v2 shaped answers, one dict per URL (10 per request). 1 lookup per URL."""
        if isinstance(urls, str):
            urls = [urls]
        urls = [_to_url(u) for u in urls]
        out = []
        for i in range(0, len(urls), 10):
            body = self.request("/api/compat/wappalyzer/v2/lookup/", {"urls": ",".join(urls[i : i + 10])})
            out.extend(body if isinstance(body, list) else [])
        return out

    def usage(self):
        """Lookups used and left on the key. Uses no lookups."""
        return self.request("/api/v1/usage")

    def changes(self, **params):
        """Domains that added or removed a technology. 10 lookups per returned row."""
        return self.request("/api/v1/techstack/changes", params)


def _technologies(client, url):
    entries = client.wappalyzer_lookup([url])
    entry = entries[0] if entries else None
    if not entry or (entry.get("errors") and not entry.get("technologies")):
        errors = (entry or {}).get("errors") or "No answer"
        raise RealDataError("; ".join(errors) if isinstance(errors, list) else str(errors), code="lookup_failed")
    return entry.get("technologies") or []


class WebPage:
    """Stands in for python-Wappalyzer's WebPage. Only the URL is used: detection runs on Real Data's side."""

    def __init__(self, url, html=None, headers=None):
        self.url = _to_url(url)
        self.html = html
        self.headers = headers or {}

    @classmethod
    def new_from_url(cls, url, verify=True, timeout=None, **kwargs):
        return cls(url)

    @classmethod
    def new_from_response(cls, response):
        return cls(getattr(response, "url", response))


class Wappalyzer:
    """Stands in for python-Wappalyzer's Wappalyzer class.

    Wappalyzer.latest(), analyze(webpage), analyze_with_versions(webpage),
    analyze_with_categories(webpage) and analyze_with_versions_and_categories(webpage)
    return the same shapes.
    """

    def __init__(self, client=None, api_key=None, **kwargs):
        self.client = client or Client(api_key=api_key)

    @classmethod
    def latest(cls, update=False, **kwargs):
        return cls(api_key=kwargs.get("api_key"))

    def _techs(self, webpage):
        url = webpage.url if isinstance(webpage, WebPage) else webpage
        return _technologies(self.client, url)

    def analyze(self, webpage):
        return {t["name"] for t in self._techs(webpage)}

    def analyze_with_versions(self, webpage):
        return {t["name"]: {"versions": list(t.get("versions") or [])} for t in self._techs(webpage)}

    def analyze_with_categories(self, webpage):
        return {t["name"]: {"categories": [c["name"] for c in t.get("categories") or []]} for t in self._techs(webpage)}

    def analyze_with_versions_and_categories(self, webpage):
        return {
            t["name"]: {
                "versions": list(t.get("versions") or []),
                "categories": [c["name"] for c in t.get("categories") or []],
            }
            for t in self._techs(webpage)
        }


def analyze(url, scan_type=None, threads=None, cookie=None, api_key=None, client=None, **kwargs):
    """Same shape as the wappalyzer (wappalyzer-next) package's analyze():
    {url: {name: {"version", "confidence", "categories", "groups"}}}. scan_type, threads and cookie are ignored."""
    client = client or Client(api_key=api_key)
    full = _to_url(url)
    result = {}
    for t in _technologies(client, full):
        versions = t.get("versions") or []
        result[t["name"]] = {
            "version": versions[0] if versions else "",
            "confidence": t.get("confidence", 100),
            "categories": [c["name"] for c in t.get("categories") or []],
            "groups": [],
        }
    return {full: result}


def parse(url, html=None, headers=None, api_key=None, client=None):
    """Same shape as the builtwith package's parse(): {category slug: [technology names]}."""
    client = client or Client(api_key=api_key)
    out = {}
    for t in _technologies(client, _to_url(url)):
        for c in t.get("categories") or [{"slug": "other"}]:
            out.setdefault(c["slug"], [])
            if t["name"] not in out[c["slug"]]:
                out[c["slug"]].append(t["name"])
    return out


def lookup(domain_or_url, api_key=None):
    return Client(api_key=api_key).lookup(domain_or_url)


def usage(api_key=None):
    return Client(api_key=api_key).usage()
