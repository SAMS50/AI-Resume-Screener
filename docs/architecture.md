# Architecture

RoleFit is a single FastAPI application that serves both the pages and the API.

| Package | Responsibility |
|---|---|
| `routes/` | HTTP endpoints and pages, without business logic |
| `services/` | Input validation, PDF parsing, skill extraction, scoring and summaries |
| `rag/` | Resume chunking and evidence retrieval |
| `dependencies/` | Reads and validates the submitted form for the routes |
| `schemas/` | Response models and documented errors |
| `middlewares/` | Request IDs, logging, limits and security headers |
| `core/` | Settings, limits, exceptions and logging setup |

Routes depend on `services/` and `rag/`, which never import routes or middleware.

## Request flow

```text
request
  -> security headers
  -> request ID, timing, log entry, crash handling
  -> size limit (7 MB per request)
  -> rate limit (/api/ only, per client address)
  -> route -> services -> response
```

Expected failures are raised as `AppError` subclasses and turned into `{"detail": ...}` in one place. Unexpected ones become a generic 500 response.

## Evidence retrieval

1. **Chunking** splits the resume at blank lines and bullets, keeps headings with the text below them, and cuts passages over 300 characters, between sentences where possible.
2. **Deduplication** drops passages whose SHA-256 hash matches an earlier one, ignoring case and spacing.
3. **Retrieval** ranks passages by TF-IDF cosine similarity to the job description and returns the top three above a minimum. Words are compared by their first five letters, and recognized skills count as extra terms, so "K8s" matches "Kubernetes".

Passages are slices of the resume, never rewritten. They do not affect the score.

Retrieval compares words, not meaning: "led a team of waiters" is not found for "supervise staff". See [testing](testing.md#retrieval-quality) for how it is measured.

## Privacy

- Resumes, job descriptions and results are processed in memory and never stored by the application.
- Logs contain the request ID, method, route pattern, status and duration. They leave out bodies, query strings, client addresses and exception messages.

## Rate limiting behind a proxy

Clients are identified by the connecting address. Behind a proxy that is the proxy itself, so all visitors would share one limit. Set `TRUSTED_PROXY_HOPS` to the number of proxies that append to `X-Forwarded-For`, and confirm the value on the actual host: too high a value lets clients choose their own address.
