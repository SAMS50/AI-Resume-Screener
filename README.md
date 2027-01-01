# RoleFit

RoleFit compares a resume with a job description and returns a match score, the matched and undetected skills, and a short summary. It is a personal learning project, meant to run on your own computer. A [hosted version](https://ai-resume-screener-4rsx.onrender.com) offers the standard analysis and may take about a minute to wake up.

## Features

- Resume input as pasted text or a PDF of up to 5 MB
- Skill matching that recognizes common aliases, such as `K8s` for Kubernetes
- Match score with a visible breakdown
- Two-to-three sentence summary generated from the results
- Related resume passages, quoted word for word
- Google Gemini feedback on projects, experience, strengths and gaps, based on retrieved resume passages with a quote for every strength (local use only)
- Automatic fallback to the standard result when Gemini is unavailable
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

### AI feedback

1. Copy `.env.example` to `.env`.
2. Set `GEMINI_API_KEY` to a key from [Google AI Studio](https://aistudio.google.com/apikey), and `AI_ANALYSIS_ENABLED` to `true`.
3. Restart the app, open the workspace and tick **Add AI feedback**.

A free-tier key is enough, but Google may then store, review and learn from what you send, and its terms forbid personal information. Use fictional resumes, such as the built-in sample.

## How It Works

1. **Keyword matching** finds skills from a [fixed vocabulary](src/rolefit/services/skills.py) in both texts. Skill coverage is the share of the job's skills that also appear in the resume.
2. **TF-IDF** turns each text into weighted word counts, and **cosine similarity** measures how closely the two align.
3. The score combines both:

```text
match_score = 100 * (0.75 * skill_coverage + 0.25 * text_similarity)
```

If the job description contains no recognized skills, the score uses text similarity alone and the result says so.

With AI feedback, RoleFit retrieves the five resume passages closest to the job description and sends them to Gemini with the job description and the results above. Each strength Gemini returns must quote a passage word for word, or it is dropped. Gemini cannot change the score. See [architecture](docs/architecture.md#ai-feedback).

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
- Gemini sees only the retrieved passages, so it can miss facts elsewhere in the resume.
- Strengths are checked against their quotes by comparing words, so a wrong claim can still pass. The overview and advice are opinions and get lighter checks.
- Scanned or image-only PDFs are not supported.
- Rate limits are kept in memory, so they reset on restart and are not shared between instances.

## Screenshots

![RoleFit homepage](docs/home.png)

![Screening workspace with the built-in sample](docs/workspace.png)
