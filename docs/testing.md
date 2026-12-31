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

Integration tests use a temporary SQLite database. CI repeats them on PostgreSQL through `TEST_DATABASE_URL`. **The tests delete every row in that database, so never point it at one you need.**

The end-to-end suite starts its own server. Set `E2E_BASE_URL` to test one that is already running.

CI runs all three suites on every pull request. They use a scripted AI provider and fictional resumes, and never call a real one.

## Live AI test

`tests/smoke` calls Gemini once with the fictional sample resume. It is skipped unless requested:

```bash
RUN_LIVE_AI_TESTS=1 pytest tests/smoke -s   # needs GEMINI_API_KEY
```

## Recorded Gemini answers

`tests/integration/test_recorded_responses.py` replays 14 answers that `gemini-3.5-flash-lite` gave for seven fictional resumes on 31 December 2026, half of them with an earlier prompt. Each finding has a verdict reviewed by hand. The sample is too small to estimate accuracy.

## Retrieval quality

`tests/integration/test_retrieval_quality.py` checks the top three passages against fictional resumes with labelled answers:

| Cases | Recall | Precision |
|---|---|---|
| 12 used to choose the settings | 0.86 | 0.76 |
| 5 written afterwards | 1.00 | 1.00 |

The second group turned out to be easy: exact word matching scores the same on it. The sets are small and written by hand, so they guard against regressions and do not estimate accuracy on real resumes.

The same tests check that every passage exists in the resume and contains the skills listed with it.
