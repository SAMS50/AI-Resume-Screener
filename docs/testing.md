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

CI runs all three suites on every pull request. They use a scripted AI provider and fictional resumes, and never call a real one.

## Live AI test

`tests/smoke` calls Gemini for two fictional resumes and checks that each answer quotes its own resume. It is skipped unless requested:

```bash
RUN_LIVE_AI_TESTS=1 pytest tests/smoke -s   # needs GEMINI_API_KEY
```

## Retrieval quality

`tests/integration/test_retrieval_quality.py` checks the top three passages against fictional resumes with labelled answers:

| Cases | Recall | Precision |
|---|---|---|
| 12 used to choose the settings | 0.86 | 0.76 |
| 5 written afterwards | 1.00 | 1.00 |

The same cases are also laid out as complete resumes, as plain text without blank lines and as PDF files. Averages for the top three passages:

| Layout | Cases | Recall | Purity | Sent to the AI provider |
|---|---|---|---|---|
| Text | 12 tuning / 5 later | 0.83 / 1.00 | 0.76 / 0.93 | 40% / 30% |
| PDF | 12 tuning / 5 later | 0.83 / 1.00 | 0.70 / 0.82 | 40% / 29% |

Purity is the share of retrieved words that belong to relevant passages. The last column is the share of the resume in the five passages meant for the AI provider. Every passage must also carry the right section.

The second group turned out to be easy: exact word matching scores the same on it. The sets are small and written by hand, so they guard against regressions and do not estimate accuracy on real resumes.

The same tests check that every passage exists in the resume and contains the skills listed with it.
