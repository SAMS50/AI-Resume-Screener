# Architecture

RoleFit is a single FastAPI application that serves both the pages and the API.

| Package | Responsibility |
|---|---|
| `routes/` | HTTP endpoints and pages, without business logic |
| `services/` | Input validation, PDF parsing, skill extraction, scoring and summaries |
| `rag/` | Resume chunking and evidence retrieval |
| `llm/` | Provider interface, Gemini client, retries, prompt and answer format |
| `dependencies/` | Reads the submitted form and provides the AI analyzer |
| `schemas/` | Response models and documented errors |
| `middlewares/` | Request IDs, logging, limits and security headers |
| `core/` | Settings, limits, exceptions and logging setup |

Routes depend on `services/` and `rag/`, which never import routes or middleware. Only `main.py` knows which AI provider is used.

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

## AI feedback

The model comments on a finished NLP result. It cannot change the score, skills or summary.

```text
consent -> skill names and rounded scores -> daily limit
  -> provider (retries, timeouts) -> Pydantic validation -> checks -> response
any failure -> NLP result with fallback_reason
```

**Input.** This is everything Gemini receives about a screening:

```json
{
  "matched_skills": ["FastAPI", "Postgres", "Python"],
  "missing_skills": ["AWS", "Docker"],
  "match_score_percent": 50,
  "text_similarity_percent": 20
}
```

Skill names come from the fixed vocabulary in `skills.py`, not from the submitted text, and percentages are rounded to tens. `AIAnalyzer.analyze` takes only the screening result, so the resume, its passages and the job description cannot reach the provider. This also rules out prompt injection through them.

**Provider calls.** At most three attempts of 10 seconds each, within 20 seconds in total. Timeouts, connection failures and statuses 408, 429 and 5xx are retried with exponential backoff.

**Checks.** Strengths may only be about matched skills, and suggestions only about missing ones. Comments that name a skill outside the result, a number of years, an expert level or a hiring verdict are dropped. If the overview fails, or no comment is left, the NLP result is shown alone. The checks do not judge the quality of the advice.

**Limits.** `AI_DAILY_LIMIT` counts analyses, each of which can take up to three calls. The count is in memory and shared by all visitors.

### Google's free-tier terms

Checked on 1 January 2027 against the [Gemini API terms](https://ai.google.dev/gemini-api/terms) effective 23 March 2026:

| Rule | How RoleFit follows it |
|---|---|
| No sensitive, confidential or personal information | Only skill names and rounded scores are sent, from the server and without a visitor's address or any identifier. Google's [privacy policy](https://policies.google.com/privacy) defines personal information as data that identifies a person or that Google can reasonably link to one |
| Not for users in the EEA, Switzerland or the UK | Visitors confirm this. Their location is not checked |
| Users are 18 or older | Visitors confirm this |
| No employment decisions without human supervision ([use policy](https://policies.google.com/terms/generative-ai/use-policy)) | The feedback addresses the applicant, and verdicts are dropped |

The terms do not say whether derived data such as a skill list counts as personal information, so this is an interpretation and not a confirmation by Google. Google may use the content and have people read it. `store` is always `false`.

## Privacy

- Resumes, job descriptions and results are processed in memory and never stored by the application.
- Submitted text never leaves the application. Skill names and rounded scores do, if the user adds AI feedback.
- Logs contain the request ID, method, route pattern, status and duration. They leave out bodies, query strings, client addresses and exception messages.

## Rate limiting behind a proxy

Clients are identified by the connecting address. Behind a proxy that is the proxy itself, so all visitors would share one limit. Set `TRUSTED_PROXY_HOPS` to the number of proxies that append to `X-Forwarded-For`, and confirm the value on the actual host: too high a value lets clients choose their own address.
