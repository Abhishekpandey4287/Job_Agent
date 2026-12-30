import httpx

from job_agent.config import get_settings
from job_agent.discovery.browser.cdp import detect_cdp


async def test_probe_prefers_configured_endpoint(monkeypatch):
    configured = "http://127.0.0.1:9228"
    monkeypatch.setattr(get_settings(), "brave_cdp_url", configured + "/")
    calls = []

    async def respond(self, url):
        calls.append(url)
        return httpx.Response(200)

    monkeypatch.setattr(httpx.AsyncClient, "get", respond)
    assert await detect_cdp() == configured
    assert calls == [configured + "/json/version"]


async def test_unavailable_endpoint_probed_once_and_fallback_ordered(monkeypatch):
    monkeypatch.setattr(get_settings(), "brave_cdp_url", "http://127.0.0.1:9222")
    calls = []

    async def respond(self, url):
        calls.append(url)
        if ":9222/" in url:
            raise httpx.ConnectError("offline")
        return httpx.Response(200 if ":9225/" in url or ":9227/" in url else 404)

    monkeypatch.setattr(httpx.AsyncClient, "get", respond)
    assert await detect_cdp() == "http://127.0.0.1:9225"
    assert len(calls) == len(set(calls)) == 9
