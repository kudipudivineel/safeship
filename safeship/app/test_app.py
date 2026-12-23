import pytest

from app import app


@pytest.fixture
def client(monkeypatch):
    monkeypatch.setenv("FAIL_RATE", "0")
    return app.test_client()


def test_shorten_and_follow(client):
    created = client.post("/api/shorten", json={"url": "https://example.com"})
    assert created.status_code == 201
    followed = client.get("/" + created.get_json()["code"])
    assert followed.status_code == 302
    assert followed.headers["Location"] == "https://example.com"


@pytest.mark.parametrize("body", [{}, [], {"url": 5}, {"url": "javascript:alert(1)"}])
def test_rejects_bad_input(client, body):
    assert client.post("/api/shorten", json=body).status_code == 400


def test_unknown_code(client):
    assert client.get("/nope").status_code == 404


def test_fail_switch_breaks_requests_but_not_health(client, monkeypatch):
    monkeypatch.setenv("FAIL_RATE", "1")
    assert client.get("/nope").status_code == 500
    assert client.get("/healthz").status_code == 200


def test_metrics_exposed(client):
    client.get("/nope")
    assert b'http_requests_total{status="404"}' in client.get("/metrics").data
