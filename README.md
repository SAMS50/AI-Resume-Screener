# RoleFit

RoleFit compares a resume with a job description and returns a match score, the matched and undetected skills, and a short summary. Try the [live demo](https://ai-resume-screener-4rsx.onrender.com), which may take about a minute to wake up on its free plan.

## Features

- Resume input as pasted text or a PDF of up to 5 MB
- Skill matching that recognizes common aliases, such as `K8s` for Kubernetes
- Match score with a visible breakdown
- Two-to-three sentence summary generated from the results
- Related resume passages, quoted word for word
- Optional Google Gemini feedback on your own result, written from skill names and rounded scores only, with automatic fallback to the standard result
- No account or resume storage, and no API key needed for the standard analysis

## Tech Stack

- **Backend:** Python, FastAPI, Scikit-learn, PyMuPDF
- **AI:** Google Gemini API
- **Frontend:** Jinja2, HTML, CSS, JavaScript

## Getting Started

Requires Python 3.12. In Windows PowerShell:

```powershell
git clone https://github.com/SAMS50/AI-Resume-Screener.git
cd AI-Resume-Screener
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn rolefit.main:app --app-dir src --reload
```

On macOS or Linux, use `.venv/bin/python` instead of `.\.venv\Scripts\python.exe`.

Open http://127.0.0.1:8000 for the app or http://127.0.0.1:8000/docs for the API documentation.

To try the AI feedback, copy `.env.example` to `.env`, set `GEMINI_API_KEY` and change `AI_ANALYSIS_ENABLED` to `true`. A free-tier key is enough.

## How It Works

1. **Keyword matching** finds skills from a [fixed vocabulary](src/rolefit/services/skills.py) in both texts. Skill coverage is the share of the job's skills that also appear in the resume.
2. **TF-IDF** turns each text into weighted word counts, and **cosine similarity** measures how closely the two align.
3. The score combines both:

```text
match_score = 100 * (0.75 * skill_coverage + 0.25 * text_similarity)
```

If the job description contains no recognized skills, the score uses text similarity alone and the result says so.

With AI feedback turned on, Gemini receives the matched and missing skill names and two rounded percentages. It never receives the resume or the job description. See [what is sent](docs/architecture.md#ai-feedback).

## Testing

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

See [testing](docs/testing.md) for the separate suites and coverage.

## Documentation

- [API reference](docs/api.md) and [OpenAPI specification](docs/openapi.json)
- [Architecture](docs/architecture.md)
- [Deployment](docs/deployment.md) and [configuration](.env.example)

## Limitations

- The score is a relevance estimate, not a hiring decision. Its weights have not been validated against hiring outcomes.
- Skills outside the vocabulary are not detected, and all skills count equally.
- Matching ignores context: "no Java required" counts as Java, a skill the candidate says they lack counts as matched, and "Spring 2024" counts as the Spring framework.
- Text similarity compares words, not meaning.
- Gemini does not see the resume, so its feedback covers only skills in the vocabulary and cannot comment on experience or wording.
- AI feedback is checked for unknown skills and hiring verdicts, not for quality. It can still be wrong.
- Scanned or image-only PDFs are not supported.
- Rate limits are kept in memory, so they reset on restart and are not shared between instances.

## Screenshots

![RoleFit homepage](docs/home.png)

![Screening workspace with the built-in sample](docs/workspace.png)
