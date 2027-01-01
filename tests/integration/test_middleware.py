import json
import logging

import pytest
from fastapi.testclient import TestClient

from rolefit.core.limits import MAX_REQUEST_BYTES
from rolefit.core.logging import JsonFormatter
from rolefit.core.settings import Settings
from rolefit.main import create_app

ANALYSIS = {"resume_text": "Python developer", "job_description": "Python and SQL"}


@pytest.fixture
def client() -> TestClient:
    return TestClient(create_app(Settings(rate_limit_per_minute=3)))


@pytest.mark.parametrize("path", ["/", "/health", "/missing"])
def test_every_response_has_security_headers_and_a_request_id(client, path):
    first, second = client.get(path), client.get(path)

    assert first.headers["X-Content-Type-Options"] == "nosniff"
    assert first.headers["X-Frame-Options"] == "DENY"
    assert "script-src" not in first.headers["Content-Security-Policy"]
    assert first.headers["Server-Timing"].startswith("app;dur=")
    assert first.headers["X-Request-ID"] != second.headers["X-Request-ID"]


def test_only_the_api_docs_may_load_scripts_from_a_cdn(client):
    policy = client.get("/docs").headers["Content-Security-Policy"]

    assert "https://cdn.jsdelivr.net" in policy


def test_api_calls_are_rate_limited(client):
    statuses = [
        client.post("/api/analyze/evidence", data=ANALYSIS).status_code
        for _ in range(3)
    ]
    blocked = client.post("/api/analyze/evidence", data=ANALYSIS)

    assert statuses == [200, 200, 200]
    assert blocked.status_code == 429
    assert 0 < int(blocked.headers["Retry-After"]) <= 60
    assert "Too many requests" in blocked.json()["detail"]
    assert client.get("/health").status_code == 200


def test_requests_that_declare_too_much_are_rejected(client):
    response = client.post(
        "/api/analyze/evidence", content=b"0" * (MAX_REQUEST_BYTES + 1)
    )

    assert response.status_code == 413
    assert "too large" in response.json()["detail"]


def test_streamed_requests_are_cut_off_at_the_limit(client):
    def body():
        yield b"resume_text="
        for _ in range(8):
            yield b"a" * (1024 * 1024)

    response = client.post(
        "/api/analyze/evidence",
        content=body(),
        headers={"Content-Type": "application/x-www-form-urlencoded"},
    )

    assert response.status_code == 413
    assert "too large" in response.json()["detail"]


def test_logs_describe_the_request_without_its_content(client, caplog):
    with caplog.at_level(logging.INFO, logger="rolefit"):
        response = client.post(
            "/api/analyze/evidence?email=asha@example.com", data=ANALYSIS
        )

    (record,) = [r for r in caplog.records if r.name == "rolefit"]
    line = JsonFormatter().format(record)
    entry = json.loads(line)
    assert entry["request_id"] == response.headers["X-Request-ID"]
    assert (entry["method"], entry["route"]) == ("POST", "/api/analyze/evidence")
    assert entry["status"] == 200
    assert entry["duration_ms"] > 0
    assert "asha" not in line
    assert "developer" not in line


def test_crashes_return_a_generic_error_and_hide_the_cause(caplog):
    app = create_app(Settings())

    @app.get("/crash")
    def crash() -> None:
        raise RuntimeError("asha@example.com")

    response = TestClient(app).get("/crash")

    assert response.status_code == 500
    assert response.json() == {"detail": "Something went wrong. Try again."}
    assert "X-Request-ID" in response.headers
    assert "Content-Security-Policy" in response.headers
    logged = "".join(JsonFormatter().format(record) for record in caplog.records)
    assert "RuntimeError" in logged
    assert "asha" not in logged
