# API

Interactive documentation is served at `/docs` (Swagger UI) and `/redoc`. The same contract is exported to [openapi.json](openapi.json).

## POST /api/analyze

Screens a resume against a job description. The request is a form, either `multipart/form-data` or, without a file, `application/x-www-form-urlencoded`.

| Field | Required | Description |
|---|---|---|
| `job_description` | Yes | Plain text, up to 50,000 characters |
| `resume_text` | One of the two | Plain text, up to 50,000 characters |
| `resume_file` | One of the two | Text-based PDF, up to 5 MB |

```bash
curl http://127.0.0.1:8000/api/analyze \
  -F "resume_text=Backend developer using Python and PostgreSQL." \
  -F "job_description=Backend developer with Python, PostgreSQL and Docker."
```

```json
{
  "match_score": 66.7,
  "matched_skills": ["Postgres", "Python"],
  "missing_skills": ["Docker"],
  "skill_coverage": 0.667,
  "text_similarity": 0.669,
  "scoring_mode": "hybrid",
  "summary": "The resume shows relevant skills for this role, including Postgres and Python. However, it gives no evidence of Docker, which makes it a partial match.",
  "summary_source": "rule_based"
}
```

The two ratios are shortened here. If the job description has no recognized skills, `scoring_mode` is `text_similarity_only` and `skill_coverage` is `null`.

## POST /api/analyze/evidence

Takes the same request and returns the same fields and errors as `/api/analyze`, plus `evidence`: up to three resume passages, most relevant first. The workspace page uses this endpoint.

```json
"evidence": [
  {
    "text": "Backend developer using Python and PostgreSQL.",
    "relevance": 0.952,
    "matched_skills": ["Postgres", "Python"]
  }
]
```

`text` is copied from the resume. `relevance` measures shared wording, not quality. The list is empty when nothing in the resume resembles the job description.

## POST /api/analyze/enhanced

Takes the same request plus `ai_consent`, which must be `true` because the job description and up to five resume passages are sent to the AI provider. Without it the request is rejected with 422 and nothing is sent.

The response has the fields of `/api/analyze/evidence` and three more:

```json
"analysis_source": "nlp_and_llm",
"ai_analysis": {
  "provider": "Google Gemini",
  "model": "gemini-3.5-flash-lite",
  "strengths": [
    {
      "claim": "The resume describes a backend developer using Python.",
      "quote": "Backend developer using Python",
      "job_need": "Backend developer with Python"
    }
  ],
  "unmet_requirements": ["Docker"]
},
"fallback_reason": null
```

The score, skills and `summary` are always computed without the model. If the AI analysis is missing, the status is still 200, `analysis_source` is `nlp`, `ai_analysis` is `null`, and `fallback_reason` is one of:

| Reason | Meaning |
|---|---|
| `unavailable` | AI analysis is off, not configured, or requested from another computer |
| `daily_limit` | Today's limit is used up |
| `no_evidence` | No resume passage relates to the job description |
| `unsafe_input` | The job description, or every relevant passage, contains instructions aimed at a model |
| `rate_limited`, `timeout`, `provider_error` | The provider failed after the allowed retries |
| `invalid_response` | The answer did not match the expected format |
| `unsupported` | No finding passed verification |

Where accounts are enabled, `/api/analyze/enhanced` uses AI only for signed-in users, who must send the CSRF token. Others get the standard result with `fallback_reason` set to `sign_in_required`.

## Accounts

These endpoints take and return JSON. They return 503 on servers without a database.

| Endpoint | Description |
|---|---|
| `POST /api/auth/register` | Creates an account with the role `USER`. Passwords need 12 to 128 characters |
| `POST /api/auth/login` | Sets the session cookie and returns `user` and `csrf_token` |
| `GET /api/auth/me` | Returns the same for the current session |
| `POST /api/auth/logout` | Ends every session of the account |

Send `csrf_token` as the `X-CSRF-Token` header with each `POST`, `PATCH` or `DELETE` request made while signed in.

## Jobs

| Endpoint | Role | Description |
|---|---|---|
| `GET /api/jobs`, `GET /api/jobs/{id}` | Any signed-in user | Published jobs |
| `GET /api/admin/jobs`, `GET /api/admin/jobs/{id}` | `ADMIN` | Your own jobs, including drafts |
| `POST /api/admin/jobs` | `ADMIN` | Creates an unpublished job from `title` and `description` |
| `PATCH /api/admin/jobs/{id}` | `ADMIN` | Changes the fields sent. `is_published` publishes or unpublishes |
| `DELETE /api/admin/jobs/{id}` | `ADMIN` | Deletes a job |

Lists take `limit` (1 to 100, default 20) and `offset`. Requests without a session get 401, a missing role 403, and jobs that are unpublished or belong to another administrator 404.

## GET /health

Returns `{"status": "ok"}` while the service is running.

## Errors

Every error has the same body, with a message that can be shown to the user:

```json
{"detail": "The uploaded file is not a PDF."}
```

`/api/analyze` has one exception: when a form field is malformed, such as text sent as `resume_file`, `detail` is the default FastAPI list of issues. Newer endpoints return a message in that case too.

| Status | Cause |
|---|---|
| 400 | The form could not be parsed |
| 413 | A text, the PDF or the whole request is too large |
| 415 | The uploaded file is not a PDF |
| 422 | A text is missing or unreadable, both resume fields were sent, AI consent is missing, or the PDF is damaged, locked or image-only |
| 429 | Too many requests; `Retry-After` gives the seconds to wait |
| 500 | Unexpected failure |

## Response headers

`X-Request-ID` identifies the request in the server logs. `Server-Timing` gives the processing time in milliseconds.

## Changing the API

Run `python scripts/export_openapi.py` and commit the result. A test fails when `openapi.json` no longer matches the application.
