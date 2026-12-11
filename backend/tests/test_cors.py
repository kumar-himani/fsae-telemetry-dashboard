from fastapi.testclient import TestClient

from app.main import DEV_ORIGIN, allowed_origins, app

client = TestClient(app)


def test_dev_server_is_always_allowed():
    assert allowed_origins(None) == [DEV_ORIGIN]
    assert allowed_origins("") == [DEV_ORIGIN]


def test_production_origins_come_from_the_environment():
    origins = allowed_origins(" https://fsae.vercel.app/ , https://example.com,")
    assert origins == [DEV_ORIGIN, "https://fsae.vercel.app", "https://example.com"]


def test_duplicates_are_ignored():
    assert allowed_origins(f"{DEV_ORIGIN},{DEV_ORIGIN}") == [DEV_ORIGIN]


def test_browser_requests_from_the_dev_server_get_cors_headers():
    response = client.get("/api/health", headers={"Origin": DEV_ORIGIN})
    assert response.headers["access-control-allow-origin"] == DEV_ORIGIN


def test_unknown_websites_do_not_get_cors_headers():
    response = client.get("/api/health", headers={"Origin": "https://not-my-site.com"})
    assert "access-control-allow-origin" not in response.headers
