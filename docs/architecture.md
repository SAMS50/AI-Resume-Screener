# Architecture

RoleFit is a single FastAPI application that serves both the pages and the API.

| Package | Responsibility |
|---|---|
| `routes/` | HTTP endpoints and pages, without business logic |
| `services/` | Input validation, PDF parsing, skill extraction, scoring and summaries |
| `rag/` | Resume chunking and evidence retrieval |
| `llm/` | Provider interface, Gemini client, retries, prompt, privacy filter and verification |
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

1. **Chunking** splits the resume at known section headings, blank lines, bullets and lines that end a sentence. Each passage stores the heading it belongs to and never spans two sections. Passages over 300 characters are cut, between sentences where possible. They do not overlap, because that did not improve retrieval. PDF text is read block by block, which keeps the gaps between paragraphs.
2. **Deduplication** drops passages that repeat an earlier one, ignoring case and spacing.
3. **Retrieval** ranks passages by TF-IDF cosine similarity to the job description and returns the top three above a minimum. Words are compared by their first five letters, and recognized skills count as extra terms, so "K8s" matches "Kubernetes".

Passages are slices of the resume, never rewritten. They do not affect the score.

Retrieval compares words, not meaning: "led a team of waiters" is not found for "supervise staff". See [testing](testing.md#retrieval-quality) for how it is measured.

## AI feedback

The model comments on a finished NLP result. It cannot change the score, skills or summary.

```text
consent -> privacy filter -> chunking and retrieval -> check of the outgoing data
  -> daily limit -> provider (retries, timeouts) -> Pydantic validation -> verification -> response
any failure -> NLP result with fallback_reason
```

**Input.** Up to five retrieved passages with their section names, the first 6,000 characters of the job description, the skill lists and the scores. Email addresses, phone numbers and links are replaced with `[removed]`, and so is the applicant's name when it is the first line. This happens before the resume is split, so a cut cannot hide part of a detail, and the finished request is checked again before it is sent. The passages returned to the user are the ones that were filtered. Names elsewhere, employers and schools can remain, so the filter does not make a real resume anonymous.

**Provider calls.** At most three attempts of 10 seconds each, within 20 seconds in total. Timeouts, connection failures and statuses 408, 429 and 5xx are retried with exponential backoff. `AI_DAILY_LIMIT` counts analyses, each of which can take up to three calls. The count is in memory.

**Verification.** What a part of the answer may say depends on its role:

| Part | Checks |
|---|---|
| Strength | The quote must appear word for word in the passage it cites. Every skill, number and other factual word of the claim must be in the quote. Sentences about missing experience, learning or plans are rejected, and limiting words such as "assisted" must be kept |
| Gap | The requirement must be copied from the job description and must not match a skill found in the resume |
| Overview and relevance | May only name skills and numbers that were sent |
| Advice | May name new tools |
| All | No hiring verdicts |

A strength or gap that fails is dropped. A failed overview, or an answer with nothing left, gives the NLP result alone.

These checks compare words, not meaning. A quote such as "reported to the manager who led the team" still supports "leading the team", so readers see each quote next to its claim. The overview can still misjudge the fit. A resume that says "no experience with Kubernetes" hides a correct gap ([#17](https://github.com/SAMS50/AI-Resume-Screener/issues/17)).

**Prompt injection.** Resume and job text is sent as JSON data, separate from the instructions, and the model has no tools. Passages that address a model are left out. The patterns catch common wording only ([#18](https://github.com/SAMS50/AI-Resume-Screener/issues/18)).

### Google's free-tier terms

Checked on 1 January 2027 against the [Gemini API terms](https://ai.google.dev/gemini-api/terms) effective 23 March 2026:

- **Data:** sensitive, confidential and personal information is forbidden. Google may use the content and have people read it. `store` is always `false`, which stops the Interactions API from keeping the request, but does not change this.
- **People:** users must be 18 or older. The free tier may not be offered to users in the EEA, Switzerland or the UK.

These rules also apply to personal projects. RoleFit therefore asks every visitor for confirmation before anything is sent. It cannot tell whether a text is fictional.

## Privacy

- Resumes, job descriptions and results are processed in memory and never stored by the application.
- Text leaves the application only for AI feedback that the user agreed to, on the hosted version as well.
- Logs contain the request ID, method, route pattern, status and duration. They leave out bodies, query strings, client addresses and exception messages.

## Rate limiting behind a proxy

Clients are identified by the connecting address. Behind a proxy that is the proxy itself, so all visitors would share one limit. Set `TRUSTED_PROXY_HOPS` to the number of proxies that append to `X-Forwarded-For`, and confirm the value on the actual host: too high a value lets clients choose their own address.
