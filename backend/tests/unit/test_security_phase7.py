import asyncio
import json
import threading

from app.core.request_limits import RequestBodyLimit


def test_oversized_password_body_rejected_before_auth_with_cors(client):
    response = client.post(
        "/api/v1/auth/login",
        content=b"x" * 70000,
        headers={"Origin": "http://localhost:3000", "Content-Type": "application/json"},
    )
    assert response.status_code == 413
    assert response.json()["error"]["code"] == "REQUEST_TOO_LARGE"
    assert response.headers["cache-control"] == "no-store"
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
    assert response.headers["x-request-id"] == response.json()["request_id"]
    assert "xxxxx" not in response.text


def test_chunked_body_is_bounded_without_content_length():
    called = []
    sent = []

    async def app(scope, receive, send):
        called.append(True)

    chunks = iter(
        [
            {"type": "http.request", "body": b"a" * 3000, "more_body": True},
            {"type": "http.request", "body": b"b" * 3000, "more_body": False},
        ]
    )

    async def receive():
        return next(chunks)

    async def send(message):
        sent.append(message)

    asyncio.run(
        RequestBodyLimit(app, maximum=4096)(
            {"type": "http", "method": "POST", "headers": []}, receive, send
        )
    )
    assert not called and sent[0]["status"] == 413
    assert json.loads(sent[1]["body"])["error"]["code"] == "REQUEST_TOO_LARGE"


def test_auth_hash_concurrency_is_bounded_and_releases(client):
    client.app.state.auth_gate = threading.BoundedSemaphore(0)
    response = client.post(
        "/api/v1/auth/login", json={"email": "test@example.org", "password": "test-only"}
    )
    assert response.status_code == 503 and response.json()["error"]["code"] == "AUTH_BUSY"
    assert response.headers["retry-after"] == "1"
    client.app.state.auth_gate = threading.BoundedSemaphore(1)
    # A validation failure must release capacity, too.
    assert client.post("/api/v1/auth/login", json={}).status_code == 422
    assert client.app.state.auth_gate.acquire(blocking=False)
    client.app.state.auth_gate.release()


def test_cross_origin_mutation_preflight_rejected(client):
    response = client.options(
        "/api/v1/alerts/invalid",
        headers={
            "Origin": "https://attacker.invalid",
            "Access-Control-Request-Method": "DELETE",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert response.status_code == 400 and "access-control-allow-origin" not in response.headers


def test_forwarded_peer_header_cannot_bypass_local_rate_limit(client):
    for i in range(20):
        response = client.post(
            "/api/v1/auth/login", json={}, headers={"X-Forwarded-For": f"192.0.2.{i}"}
        )
        assert response.status_code == 422
    response = client.post(
        "/api/v1/auth/login", json={}, headers={"X-Forwarded-For": "203.0.113.99"}
    )
    assert response.status_code == 429
