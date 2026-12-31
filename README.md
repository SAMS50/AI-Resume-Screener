# RoleFit

RoleFit compares a resume with a job description and returns a match score, the matched and undetected skills, and a short summary. It is an aid for reviewing resumes, not an automated hiring decision system.

**Live demo:** https://ai-resume-screener-4rsx.onrender.com (on a free plan, so the first visit after a quiet period can take about a minute)

![RoleFit homepage](docs/home.png)

![Screening workspace showing the built-in sample](docs/workspace.png)

## Features

- Open to everyone, with no account or sign-up
- Resume input as pasted text or a PDF of up to 5 MB
- Skill extraction with alias handling, such as `K8s` for Kubernetes
- Match score with a visible breakdown
- Rule-based summary, with no API key or external service needed

Built with Python, FastAPI, PyMuPDF, scikit-learn, Jinja2 and plain HTML, CSS and JavaScript.

The examples on the product pages are computed by the scoring engine from the built-in fictional sample. Animations are switched off for visitors who prefer reduced motion.

## Setup

Requires Python 3.12. In Windows PowerShell:

```powershell
git clone https://github.com/SAMS50/AI-Resume-Screener.git
cd AI-Resume-Screener
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload
```

On macOS or Linux, use `.venv/bin/python` instead of `.\.venv\Scripts\python.exe`.

Open http://127.0.0.1:8000/screen, select **Use sample** or enter your own resume and job description, then select **Analyze resume**.

Run the tests with:

```powershell
.\.venv\Scripts\python.exe -m pytest
```

## Pages and API

| Endpoint | Purpose |
| --- | --- |
| `GET /` | Homepage |
| `GET /features` | What each part of a result shows |
| `GET /how-it-works` | Three-step walkthrough |
| `GET /screen` | Screening workspace |
| `GET /about` | Scoring methodology and privacy |
| `GET /health` | Health check |
| `POST /api/analyze` | Analyze a resume |
| `GET /docs` | Interactive API documentation |

`POST /api/analyze` takes multipart form data: `job_description`, plus either `resume_text` or `resume_file`.

```powershell
curl.exe -F "resume_text=Python developer using Git" -F "job_description=Python developer with Docker" http://127.0.0.1:8000/api/analyze
```

Invalid input returns an error message in `detail`, with status 413 (too large), 415 (not a PDF) or 422 (unusable text or PDF).

## How scoring works

```
match_score = 100 * (0.75 * skill_coverage + 0.25 * text_similarity)
```

- **Skill coverage** is the share of skills recognized in the job description that also appear in the resume. Each skill counts once, however often it is repeated.
- **Text similarity** is the cosine similarity of the two texts' TF-IDF vectors.

If no skills are recognized in the job description, the score uses text similarity alone and `scoring_mode` is `text_similarity_only`.

Skills come from a fixed vocabulary in [`app/services/skills.py`](app/services/skills.py). To support a new skill, add it there with its aliases.

## Limitations

- Skills outside the vocabulary are not detected. A missing skill means it was not found in the text, not that the candidate lacks it.
- Matching ignores context, so "no Java required" still counts as Java. All skills have equal weight, whether required or optional.
- Text similarity compares words, not meaning. With only two documents, TF-IDF behaves much like weighted word overlap.
- The weights and the summary's strong, partial and weak labels are heuristics. They have not been validated against hiring outcomes.
- Scanned or image-only PDFs are not supported.
- There are no user accounts, and results are not saved.
