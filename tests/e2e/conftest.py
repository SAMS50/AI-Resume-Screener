import os
import socket
import subprocess
import sys
import time
from collections.abc import Iterator
from contextlib import contextmanager

import httpx
import pytest

STARTUP_TIMEOUT_SECONDS = 60


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def _wait_until_healthy(base_url: str, server: subprocess.Popen) -> None:
    deadline = time.monotonic() + STARTUP_TIMEOUT_SECONDS
    while time.monotonic() < deadline:
        if server.poll() is not None:
            pytest.fail(f"The server exited with code {server.returncode}.")
        try:
            if httpx.get(f"{base_url}/health").is_success:
                return
        except httpx.TransportError:
            time.sleep(0.2)
    pytest.fail("The server did not become healthy in time.")


@contextmanager
def _run_server(app: str) -> Iterator[str]:
    port = _free_port()
    server = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", app]
        + ["--app-dir", "src", "--port", str(port), "--log-level", "warning"],
        env={**os.environ, "PYTHONPATH": "."},
    )
    try:
        url = f"http://127.0.0.1:{port}"
        _wait_until_healthy(url, server)
        yield url
    finally:
        server.terminate()
        server.wait(timeout=10)


@pytest.fixture(scope="session")
def base_url() -> Iterator[str]:
    """Use E2E_BASE_URL when set, otherwise start a local server."""
    if external_url := os.environ.get("E2E_BASE_URL"):
        yield external_url.rstrip("/")
        return
    with _run_server("rolefit.main:app") as url:
        yield url


@pytest.fixture(scope="session")
def http(base_url: str) -> Iterator[httpx.Client]:
    with httpx.Client(base_url=base_url, timeout=30) as client:
        yield client


@pytest.fixture(scope="session")
def ai_http() -> Iterator[httpx.Client]:
    """A client for a server whose AI provider is scripted."""
    with (
        _run_server("tests.e2e.ai_app:app") as url,
        httpx.Client(base_url=url, timeout=30) as client,
    ):
        yield client
