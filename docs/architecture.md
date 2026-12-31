# Architecture

RoleFit is a single FastAPI application that serves both the pages and the API.

| Package | Responsibility |
|---|---|
| `routes/` | HTTP endpoints and pages, without business logic |
| `services/` | Input validation, PDF parsing, skill extraction, scoring, summaries, accounts and jobs |
| `models/`, `dao/` | Database tables and the queries on them |
| `rag/` | Resume chunking and evidence retrieval |
| `llm/` | Provider interface, Gemini client, retries, prompt, privacy filter and verification |
| `dependencies/` | Reads the submitted form, identifies the user and checks roles and AI access |
| `schemas/` | Response models and documented errors |
| `middlewares/` | Request IDs, logging, limits and security headers |
| `core/` | Settings, limits, exceptions, logging, database connection, passwords and tokens |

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

## AI analysis

The model adds findings to a finished NLP result. It cannot change the score, skills or summary.

```text
consent -> availability -> relevant passages -> privacy filter -> daily limit
  -> provider (retries, timeouts) -> Pydantic validation -> verification -> response
any failure -> NLP result with fallback_reason
```

**Input.** Up to five retrieved passages, the first 6,000 characters of the job description and the skill lists. Email addresses, phone numbers and links are removed, and so is the candidate's name when it is the first line. Names elsewhere, employers and schools can remain.

**Provider calls.** At most three attempts of 10 seconds each, within 20 seconds in total. Timeouts, connection failures and statuses 408, 429 and 5xx are retried with exponential backoff.

**Verification.** Findings that fail any check are dropped:

- The quote must appear word for word in the passage it cites.
- Every skill, number and other factual word in the claim must be in the quote.
- Sentences about missing experience, learning or plans are never strengths. Limiting words such as "assisted" must be kept in the claim.
- The related job requirement, `job_need`, must be copied from the job description and share a skill or factual word with the quote. If not, only that link is left out.
- Hiring verdicts are rejected.
- An unmet requirement must be copied from the job description and must not match a skill found in the resume. A resume that says "no experience with Kubernetes" therefore hides a correct finding ([#17](https://github.com/SAMS50/AI-Resume-Screener/issues/17)).

These checks compare words, not meaning. A quote such as "reported to the manager who led the team" still supports "leading the team", so readers see each quote next to its claim. Fair paraphrases can be rejected.

**Prompt injection.** Resume and job text is sent as JSON data, separate from the instructions, and the model has no tools. Passages that address a model are left out. The patterns catch common wording only. A planted sentence they miss can serve as a genuine quote, so a model that repeats it would pass verification ([#18](https://github.com/SAMS50/AI-Resume-Screener/issues/18)). It still could not change the score, and readers see the quote.

**Availability.** AI analysis needs `AI_ANALYSIS_ENABLED`, an API key and `GEMINI_BILLING_CONFIRMED`. With accounts, only signed-in users can use it, and the daily limit is stored in the database. Without accounts the limit is held in memory, so only requests from the same computer are answered. If usage cannot be counted, no call is made. The limit counts analyses, each of which can take up to three billable calls, and is shared by all users, so one user can use it up.

### Gemini data handling

Checked on 31 December 2026 against the [terms](https://ai.google.dev/gemini-api/terms) effective 23 March 2026 and the [data retention page](https://ai.google.dev/gemini-api/docs/zdr):

- **With billing:** Google does not use prompts or responses to improve its products and acts as a data processor. It logs them for a limited period to detect abuse.
- **Without billing:** Google may use the content and have people read it, and the terms forbid personal information. An API key does not show which case applies, hence `GEMINI_BILLING_CONFIRMED`.
- **Storage:** the Interactions API keeps requests for 55 days on the paid tier unless `store` is `false`. RoleFit always sends `false`.
- **Use:** the terms require users to be 18 or older, and Google's [use policy](https://policies.google.com/terms/generative-ai/use-policy) forbids automated employment decisions without human supervision.

## Accounts and access

Accounts are optional. Without `DATABASE_URL`, their endpoints return 503 and everything else works as before.

- **Passwords** are hashed with Argon2id. Unknown accounts take the same path as known ones, so sign-in does not reveal which emails exist. Registration does, with a 409 response.
- **Sessions** are signed tokens that expire after 60 minutes, kept in an `HttpOnly`, `Secure`, `SameSite=Lax` cookie. Signing out ends all sessions of the account.
- **Roles** are read from the database on every request. Registration rejects a `role` field, and only the [command line](database.md#create-an-administrator) creates administrators.
- **Ownership:** administrators reach only their own jobs, and users only published ones. Anything else returns 404, so its existence is not revealed.
- **CSRF:** requests that change something need the `X-CSRF-Token` header, which is bound to the session. Sign-in and registration reject requests from other sites.
- **Sign-in attempts** are limited to 5 per client and account and 20 per account in 15 minutes. Someone can therefore block an account for a while by guessing on purpose. The counts are in memory.

## Privacy

- Resumes, job descriptions and results are processed in memory and never stored by the application.
- With accounts, the database holds emails, password hashes, job descriptions and a daily count of AI analyses. Nothing links the count to a user.
- Text leaves the application only for an AI analysis the user agreed to.
- Logs contain the request ID, method, route pattern, status and duration. They leave out bodies, query strings, client addresses and exception messages.

## Rate limiting behind a proxy

Clients are identified by the connecting address. Behind a proxy that is the proxy itself, so all visitors would share one limit. Set `TRUSTED_PROXY_HOPS` to the number of proxies that append to `X-Forwarded-For`, and confirm the value on the actual host: too high a value lets clients choose their own address.
