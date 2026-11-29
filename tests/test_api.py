from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from api import main
from investor import db
from investor.config import settings

TOKEN = "test-token-123"
GOOD = {"Authorization": f"Bearer {TOKEN}"}
FIXTURE = Path(__file__).parent / "fixtures" / "sample_portfolio.xlsx"


@pytest.fixture
def client(tmp_path, monkeypatch):
    """Temporary database and input folder: the tests never touch real data."""
    monkeypatch.setattr(settings, "db_path", tmp_path / "api.db")
    monkeypatch.setattr(settings, "webhook_token", TOKEN)
    monkeypatch.setattr(main, "INPUT", tmp_path / "input")
    return TestClient(main.app)


def api_routes():
    return [(method.upper(), path) for path, ops in main.app.openapi()["paths"].items()
            if path.startswith("/api/") for method in ops]


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer wrong"}, {"Authorization": TOKEN}])
def test_every_api_route_rejects_a_missing_or_wrong_token(client, headers):
    routes = api_routes()
    assert len(routes) >= 4
    for method, path in routes:
        assert client.request(method, path, headers=headers).status_code == 401, (method, path)
    assert db.snapshot_history() == [] and not main.INPUT.exists()


@pytest.mark.parametrize("token", ["", "change-me", "generate-me"])
def test_placeholder_token_is_refused(client, monkeypatch, token):
    monkeypatch.setattr(settings, "webhook_token", token)
    assert client.get("/api/history", headers={"Authorization": f"Bearer {token}"}).status_code == 503


def test_health_stays_open(client):
    assert client.get("/health").status_code == 200


def test_ingest_never_overwrites(client):
    main.INPUT.mkdir()
    existing = main.INPUT / "book.xlsx"
    existing.write_bytes(b"original")
    r = client.post("/api/ingest", headers=GOOD, files={"file": ("book.xlsx", FIXTURE.read_bytes())})
    assert r.status_code == 200 and r.json()["holdings"] == 21 and r.json()["saved_as"] != "book.xlsx"
    assert existing.read_bytes() == b"original"
    assert client.get("/api/history", headers=GOOD).json()[0]["id"] == r.json()["snapshot_id"]


def test_ingest_rejects_other_file_types(client):
    r = client.post("/api/ingest", headers=GOOD, files={"file": ("notes.txt", b"x")})
    assert r.status_code == 400 and not main.INPUT.exists()
