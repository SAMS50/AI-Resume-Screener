# Testing

```bash
pip install -r requirements-dev.txt
pytest                                   # everything
pytest tests/unit tests/integration --cov  # with the 90% coverage gate
pytest tests/e2e                         # HTTP requests to a running server
```

| Suite | Scope |
|---|---|
| `tests/unit` | One module at a time |
| `tests/integration` | The application in process, through its API and pages |
| `tests/e2e` | HTTPX requests to a real server process |

The end-to-end suite starts its own server. Set `E2E_BASE_URL` to test one that is already running.

CI runs all three suites on every pull request.
