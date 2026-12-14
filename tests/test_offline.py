"""Offline tests against a local mock of the Real Data API."""

import json
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlsplit

import pytest

import realdata_techstack as rt

TECH = {
    "slug": "shopify",
    "name": "Shopify",
    "versions": ["2.0"],
    "categories": [{"id": 6, "slug": "ecommerce", "name": "Ecommerce"}],
    "confidence": 100,
}
STATE = {"hits": [], "fail429": 0}


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def _send(self, status, body):
        data = json.dumps(body).encode()
        self.send_response(status)
        self.send_header("content-type", "application/json")
        self.send_header("content-length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        u = urlsplit(self.path)
        q = {k: v[0] for k, v in parse_qs(u.query).items()}
        STATE["hits"].append((u.path, q))
        if self.headers.get("x-api-key") != "rd_test":
            return self._send(403, {"message": "Invalid API key"})
        if STATE["fail429"] > 0:
            STATE["fail429"] -= 1
            return self._send(429, {"message": "Too many requests"})
        if u.path == "/api/compat/wappalyzer/v2/lookup/":
            urls = q["urls"].split(",")
            return self._send(
                200, [{"url": x, "errors": ["Unreachable"]} if "bad" in x else {"url": x, "technologies": [TECH]} for x in urls]
            )
        if u.path == "/api/v1/techstack":
            return self._send(200, {"domain": q["domain"], "technologies": []})
        if u.path == "/api/v1/usage":
            return self._send(200, {"used": 1, "limit": 1000, "remaining": 999})
        return self._send(404, {"message": "not found"})


@pytest.fixture(scope="module")
def base():
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    yield "http://127.0.0.1:%d" % srv.server_address[1]
    srv.shutdown()


@pytest.fixture(autouse=True)
def reset(monkeypatch):
    STATE["hits"] = []
    STATE["fail429"] = 0
    monkeypatch.delenv("REALDATA_API_KEY", raising=False)


def client(base, key="rd_test"):
    return rt.Client(api_key=key, base_url=base)


def test_python_wappalyzer_shapes(base):
    w = rt.Wappalyzer(client=client(base))
    page = rt.WebPage.new_from_url("https://shop.example.com")
    assert w.analyze(page) == {"Shopify"}
    assert w.analyze_with_versions(page) == {"Shopify": {"versions": ["2.0"]}}
    assert w.analyze_with_categories(page) == {"Shopify": {"categories": ["Ecommerce"]}}
    assert w.analyze_with_versions_and_categories(page) == {"Shopify": {"versions": ["2.0"], "categories": ["Ecommerce"]}}


def test_wappalyzer_next_analyze(base):
    r = rt.analyze("example.com", scan_type="full", client=client(base))
    assert r == {"https://example.com": {"Shopify": {"version": "2.0", "confidence": 100, "categories": ["Ecommerce"], "groups": []}}}


def test_builtwith_parse(base):
    assert rt.parse("example.com", client=client(base)) == {"ecommerce": ["Shopify"]}


def test_lookup_domain_and_usage(base):
    c = client(base)
    assert c.lookup("https://www.Example.com/x")["domain"] == "example.com"
    assert c.usage()["remaining"] == 999


def test_batches_of_ten(base):
    out = client(base).wappalyzer_lookup(["s%d.example" % i for i in range(23)])
    assert len(out) == 23
    assert len(STATE["hits"]) == 3


def test_missing_key(base):
    with pytest.raises(rt.RealDataError) as e:
        rt.Client(base_url=base).usage()
    assert e.value.code == "missing_api_key"
    assert "packs" in str(e.value)
    assert STATE["hits"] == []


def test_wrong_key(base):
    with pytest.raises(rt.RealDataError) as e:
        client(base, "rd_wrong").usage()
    assert e.value.status == 403


def test_per_url_error(base):
    with pytest.raises(rt.RealDataError, match="Unreachable"):
        rt.analyze("bad.example", client=client(base))


def test_retry_429(base):
    STATE["fail429"] = 2
    assert client(base).usage()["used"] == 1
    assert len(STATE["hits"]) == 3


def test_cli(base, monkeypatch):
    env = {"REALDATA_API_KEY": "rd_test", "REALDATA_BASE_URL": base, "PATH": ""}
    import os

    env = {**os.environ, **env}
    r = subprocess.run([sys.executable, "-m", "realdata_techstack", "example.com"], env=env, capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    assert "Shopify" in json.loads(r.stdout)["https://example.com"]
    env["REALDATA_API_KEY"] = ""
    r = subprocess.run([sys.executable, "-m", "realdata_techstack", "example.com"], env=env, capture_output=True, text=True)
    assert r.returncode == 1
    assert "tech-stack-api" in r.stderr
