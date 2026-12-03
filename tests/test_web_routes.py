"""Routes for the landing page and the console (TempoQ rename, Dec 2026)."""
import pytest


@pytest.fixture(scope="module")
def client():
    from fastapi.testclient import TestClient
    from webapp.app import app
    return TestClient(app)


def test_root_serves_landing(client):
    r = client.get("/")
    assert r.status_code == 200
    assert "<title>TempoQ" in r.text and 'href="/app' in r.text


def test_console_at_app(client):
    r = client.get("/app")
    assert r.status_code == 200
    assert 'id="setup-form"' in r.text


@pytest.mark.parametrize("old,new", [
    ("/?api=/api/v1/runs", "/app?api=%2Fapi%2Fv1%2Fruns"),
    ("/?demo=ghz-bug", "/app?demo=ghz-bug"),
    ("/console", "/app"),
])
def test_old_console_links_redirect(client, old, new):
    r = client.get(old, follow_redirects=False)
    assert r.status_code == 307
    assert r.headers["location"] == new


def test_landing_assets_are_local(client):
    html = client.get("/").text
    assert "http://" not in html.replace("http://www.w3.org", "")
    for asset in ("/static/landing.css", "/static/landing.js", "/static/mark.svg"):
        assert client.get(asset).status_code == 200
