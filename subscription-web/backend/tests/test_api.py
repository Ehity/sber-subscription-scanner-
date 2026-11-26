"""Интеграционные тесты API через fastapi.testclient.TestClient."""

import asyncio
from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import main
import storage
from main import app
from test_generator import generate_test_csv

client = TestClient(app)
SESSION_A = "a" * 32
SESSION_B = "b" * 32
HEADERS_A = {"X-Session-ID": SESSION_A}
HEADERS_B = {"X-Session-ID": SESSION_B}


def _monthly_csv(name: str = "NETFLIX.COM 866-579-7172 US", amount: float = 599.0) -> bytes:
    start = date.today() - timedelta(days=200)
    lines = ["Date,Description,Amount"]
    for i in range(6):
        d = start + timedelta(days=30 * i)
        lines.append(f"{d.isoformat()},{name},-{amount:.2f}")
    return "\n".join(lines).encode("utf-8")


def test_health():
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["service"] == "Сбер.Сканер Подписок"


def test_session_header_is_required_and_validated():
    assert client.get("/api/subscriptions").status_code == 422
    assert client.get("/api/subscriptions", headers={"X-Session-ID": "short"}).status_code == 400


def test_subscriptions_empty_initially():
    r = client.get("/api/subscriptions", headers=HEADERS_A)
    assert r.status_code == 200
    body = r.json()
    assert body["subscriptions"] == []
    assert body["mock"] is False


def test_upload_detects_subscription_and_enriches():
    r = client.post(
        "/api/upload",
        files={"file": ("statement.csv", _monthly_csv(), "text/csv")},
        headers=HEADERS_A,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["subscriptions"]) == 1
    sub = body["subscriptions"][0]
    assert sub["name"] == "Netflix"
    assert sub["period"] == "ежемесячно"
    assert sub["cancel_url"]
    assert body["total_monthly"] == 599.0


def test_state_survives_server_restart():
    client.post(
        "/api/upload",
        files={"file": ("statement.csv", _monthly_csv(), "text/csv")},
        headers=HEADERS_A,
    )
    state = storage.load_state(SESSION_A)
    assert state is not None
    assert len(state["subscriptions"]) == 1
    assert state["subscriptions"][0]["name"] == "Netflix"


def test_sessions_are_isolated():
    client.post(
        "/api/upload",
        files={"file": ("statement.csv", _monthly_csv(), "text/csv")},
        headers=HEADERS_A,
    )
    assert client.get("/api/subscriptions", headers=HEADERS_B).json()["subscriptions"] == []

    client.post(
        "/api/upload",
        files={"file": ("statement.csv", _monthly_csv(amount=899.0), "text/csv")},
        headers=HEADERS_B,
    )
    assert client.get("/api/subscriptions", headers=HEADERS_A).json()["total_monthly"] == 599.0
    assert client.get("/api/subscriptions", headers=HEADERS_B).json()["total_monthly"] == 899.0

    client.post("/api/reset", headers=HEADERS_B)
    assert client.get("/api/subscriptions", headers=HEADERS_B).json()["subscriptions"] == []
    assert len(client.get("/api/subscriptions", headers=HEADERS_A).json()["subscriptions"]) == 1


def test_upload_generated_test_csv():
    csv_bytes = generate_test_csv()
    r = client.post(
        "/api/upload",
        files={"file": ("gen.csv", csv_bytes, "text/csv")},
        headers=HEADERS_A,
    )
    assert r.status_code == 200
    body = r.json()
    assert len(body["subscriptions"]) >= 1
    assert body["total_monthly"] > 0


def test_upload_without_subscriptions_shows_real_expenses():
    lines = ["Date,Description,Amount"]
    for d, amt in [
        (date(2026, 6, 1), 150.33),
        (date(2026, 6, 15), 900.10),
        (date(2026, 7, 2), 45.99),
        (date(2026, 8, 9), 1200.0),
    ]:
        lines.append(f"{d.isoformat()},MAGAZIN MAGNIT,-{amt}")
    r = client.post(
        "/api/upload",
        files={"file": ("noise.csv", "\n".join(lines).encode(), "text/csv")},
        headers=HEADERS_A,
    )
    assert r.status_code == 200
    body = r.json()
    assert body["subscriptions"] == []
    assert body["total_monthly"] == 0
    assert "не найдено" in body["message"]


def test_reset_clears_only_current_session():
    client.post(
        "/api/upload",
        files={"file": ("statement.csv", _monthly_csv(), "text/csv")},
        headers=HEADERS_A,
    )
    r = client.post("/api/reset", headers=HEADERS_A)
    assert r.status_code == 200
    assert r.json() == {"status": "reset"}
    assert storage.load_state(SESSION_A) is None
    assert client.get("/api/subscriptions", headers=HEADERS_A).json()["subscriptions"] == []


def test_upload_rejects_unsupported_format():
    r = client.post(
        "/api/upload",
        files={"file": ("doc.xlsx", b"fake", "application/octet-stream")},
        headers=HEADERS_A,
    )
    assert r.status_code == 422


def test_upload_rejects_empty_file():
    r = client.post(
        "/api/upload",
        files={"file": ("empty.csv", b"", "text/csv")},
        headers=HEADERS_A,
    )
    assert r.status_code == 400


def test_upload_rejects_oversized_file(monkeypatch):
    monkeypatch.setattr(main, "MAX_UPLOAD_BYTES", 4)
    r = client.post(
        "/api/upload",
        files={"file": ("large.csv", b"12345", "text/csv")},
        headers=HEADERS_A,
    )
    assert r.status_code == 413
    assert "лимит" in r.json()["detail"]


def test_upload_rejects_oversized_request_before_parsing(monkeypatch):
    monkeypatch.setattr(main, "MAX_REQUEST_BYTES", 4)

    def fail_parse(_content):
        raise AssertionError("multipart parser must not receive an oversized request")

    monkeypatch.setattr(main, "parse_csv", fail_parse)
    r = client.post(
        "/api/upload",
        files={"file": ("large.csv", b"12345", "text/csv")},
        headers=HEADERS_A,
    )
    assert r.status_code == 413


def test_upload_body_limit_rejects_chunked_request(monkeypatch):
    monkeypatch.setattr(main, "MAX_REQUEST_BYTES", 4)

    async def scenario():
        sent = []
        delivered = False

        async def receive():
            nonlocal delivered
            if not delivered:
                delivered = True
                return {"type": "http.request", "body": b"12345", "more_body": False}
            return {"type": "http.disconnect"}

        async def send(message):
            sent.append(message)

        scope = {
            "type": "http",
            "asgi": {"version": "3.0"},
            "http_version": "1.1",
            "method": "POST",
            "scheme": "http",
            "path": "/api/upload",
            "raw_path": b"/api/upload",
            "query_string": b"",
            "headers": [
                (b"x-session-id", SESSION_A.encode()),
                (b"content-type", b"multipart/form-data; boundary=test"),
            ],
            "client": ("127.0.0.1", 12345),
            "server": ("127.0.0.1", 8010),
        }
        await main.app(scope, receive, send)
        return sent

    sent = asyncio.run(scenario())
    assert sent[0]["status"] == 413


def test_storage_expires_old_sessions_and_caps_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(storage, "_DB_PATH", tmp_path / "scanner.db")
    monkeypatch.setattr(storage, "MAX_SESSIONS", 2)
    storage.save_state("session-old", {"value": 1})
    with storage._connect() as conn:
        conn.execute(
            "UPDATE session_state SET updated_at = datetime('now', '-31 days') WHERE session_id = ?",
            ("session-old",),
        )
    storage.save_state("session-new", {"value": 2})
    assert storage.load_state("session-old") is None

    monkeypatch.setattr(storage, "MAX_SESSIONS", 1)
    storage.save_state("session-third", {"value": 3})
    assert storage.load_state("session-new") is None
    assert storage.load_state("session-third") == {"value": 3}


def test_cors_is_not_open():
    r = client.get("/api/health", headers={"Origin": "https://example.com"})
    assert "access-control-allow-origin" not in r.headers


def test_generate_letter():
    r = client.post("/api/generate-letter", json={"name": "Netflix", "amount": 599.0})
    assert r.status_code == 200
    letter = r.json()["letter"]
    assert "Netflix" in letter
    assert "599.00" in letter
    assert "cancel my subscription" in letter
    assert "782" not in letter


def test_generate_letter_foreign_service_is_english():
    r = client.post("/api/generate-letter", json={"name": "Netflix", "amount": 599.0})
    assert r.status_code == 200
    letter = r.json()["letter"]
    assert "cancel my subscription" in letter
    assert "782" not in letter
    assert "Защите прав потребителей" not in letter


def test_generate_letter_ru_service_keeps_laws():
    r = client.post("/api/generate-letter", json={"name": "Яндекс Плюс", "amount": 399.0})
    assert r.status_code == 200
    letter = r.json()["letter"]
    assert "782" in letter
    assert "руб./мес" in letter


def test_generate_letter_world_class_is_ru():
    r = client.post("/api/generate-letter", json={"name": "WORLD CLASS"})
    assert r.status_code == 200
    assert "782" in r.json()["letter"]


def test_generate_letter_unknown_latin_defaults_to_ru():
    r = client.post("/api/generate-letter", json={"name": "Steam"})
    assert r.status_code == 200
    assert "782" in r.json()["letter"]


def test_generate_letter_unknown_latin_name_is_ru():
    r = client.post("/api/generate-letter", json={"name": "Moscow Rus", "amount": 394.0})
    assert r.status_code == 200
    letter = r.json()["letter"]
    assert "782" in letter
    assert "cancel my subscription" not in letter


def test_spa_routes_serve_index_and_block_traversal(tmp_path):
    dist = tmp_path / "dist"
    (dist / "assets").mkdir(parents=True)
    index = "<!doctype html><title>scanner</title>"
    (dist / "index.html").write_text(index, encoding="utf-8")
    (tmp_path / "secret.txt").write_text("secret", encoding="utf-8")
    spa_app = FastAPI()
    main.register_spa_routes(spa_app, dist)

    with TestClient(spa_app) as spa_client:
        assert spa_client.get("/").text == index
        assert spa_client.get("/calendar/deep-link").text == index
        assert spa_client.get("/%2e%2e/secret.txt").text == index


def test_spa_candidate_rejects_symlink_escape(tmp_path):
    dist = tmp_path / "dist"
    dist.mkdir()
    (dist / "index.html").write_text("index", encoding="utf-8")
    secret = tmp_path / "secret.txt"
    secret.write_text("secret", encoding="utf-8")
    link = dist / "linked.txt"
    try:
        link.symlink_to(secret)
    except OSError:
        pytest.skip("создание symlink недоступно в этой среде")
    assert main._spa_candidate("linked.txt", dist) == dist / "index.html"
