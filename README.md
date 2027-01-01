# RoleFit

RoleFit compares a resume with a job description. It calculates a match score, lists matched and undetected skills, and can add feedback from Google Gemini that quotes the resume. It is a personal learning project.

- **Live app:** https://ai-resume-screener-4rsx.onrender.com (may take about a minute to wake up)
- **Source code:** https://github.com/SAMS50/AI-Resume-Screener

![Screening workspace showing a standard result](docs/workspace.png)

## Features

- Resume input as pasted text or a text-based PDF of up to 5 MB
- Skill matching against 121 skills, including aliases such as `K8s` for Kubernetes
- A repeatable match score with a visible breakdown and a short summary
- Retrieval of the resume passages most relevant to the job (RAG)
- Optional live Gemini feedback on projects, experience, skills and gaps
- A resume quote for every strength that Gemini reports
- Automatic fallback to the standard result when Gemini is unavailable

## Tech Stack

- **Backend:** Python 3.12, FastAPI, Pydantic
- **Text analysis:** scikit-learn, PyMuPDF
- **AI:** Google Gemini API (`gemini-3.5-flash-lite` by default)
- **Frontend:** Jinja2, HTML, CSS, JavaScript
- **Testing:** pytest, GitHub Actions

## How It Works

1. **Extract:** read the pasted text or the text of the PDF.
2. **Score:** find known skills in both texts and measure their similarity with TF-IDF and cosine similarity.

   ```text
   match_score = 100 * (0.75 * skill_coverage + 0.25 * text_similarity)
   ```

   If the job description has no known skills, only text similarity counts.
3. **Retrieve:** split the resume at section headings, paragraphs, bullets and sentences into passages of up to 300 characters. Each passage keeps its section name and never spans two sections. Rank the passages by similarity to the job description.
4. **Analyze (optional):** remove contact details and the name before splitting the resume, check the finished request again, then send up to five passages, the job description and the screening results to Gemini, which returns structured JSON.
5. **Verify:** drop strengths whose quote or facts are not in the cited passage, and gaps that are not in the job description or match a skill in the resume.

Gemini never changes the score. If it fails or its answer does not pass the checks, the standard result is shown with a note. See [architecture](docs/architecture.md) for details.

## Local Setup

Requires Python 3.12. In Windows PowerShell:

```powershell
git clone https://github.com/SAMS50/AI-Resume-Screener.git
cd AI-Resume-Screener
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env
.\.venv\Scripts\python.exe -m uvicorn rolefit.main:app --app-dir src
```

Open http://127.0.0.1:8000. On macOS or Linux, use `.venv/bin/python` and `cp`.

### Environment variables

The standard analysis needs no configuration. For Gemini feedback, create a key in [Google AI Studio](https://aistudio.google.com/apikey), set these values in `.env` and restart the app:

```text
AI_ANALYSIS_ENABLED=true
GEMINI_API_KEY=your-gemini-api-key
```

| Optional setting | Default | Purpose |
|---|---|---|
| `GEMINI_MODEL` | `gemini-3.5-flash-lite` | Gemini model |
| `AI_DAILY_LIMIT` | `20` | AI analyses per day, shared by all users |
| `RATE_LIMIT_PER_MINUTE` | `30` | API requests per client address |

Git ignores `.env`. Never commit the key.

## API

| Endpoint | Purpose |
|---|---|
| `POST /api/analyze/evidence` | Score, skills, summary and related resume passages |
| `POST /api/analyze/enhanced` | The same, with Gemini feedback; requires `ai_consent=true` |
| `GET /health` | Service status |

Swagger UI is at `/docs`, both [online](https://ai-resume-screener-4rsx.onrender.com/docs) and [locally](http://127.0.0.1:8000/docs).

## Testing

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
.\.venv\Scripts\python.exe -m pytest
```

The suite has 410 tests: 391 unit and integration tests and 19 end-to-end tests. They use a scripted AI provider. One more test calls the real Gemini API and is skipped by default; see [testing](docs/testing.md).

## Data Handling

- Resumes, job descriptions and results are not stored by RoleFit, and their content is not logged.
- Nothing is sent to Gemini unless the user accepts the disclosure and ticks **Enable AI feedback**. This applies to the live app too.
- With AI feedback, Google receives up to five resume passages, up to 6,000 characters of the job description, the skill lists and the scores.
- Email addresses, phone numbers and links are removed first, and so is a name on the first line of the resume. Other names, employers and schools can remain.
- On Gemini's free tier, Google may use this content to improve its products and have people review it. Its [terms](https://ai.google.dev/gemini-api/terms) forbid submitting sensitive, confidential or personal information.

**Use fictional resumes for AI feedback.** The app asks for confirmation but cannot check whether a text is fictional.

## Limitations

- The score is a relevance estimate, not a hiring decision, and has not been validated against hiring outcomes.
- Skills outside the vocabulary are not detected, and all skills count equally.
- Matching ignores context, so "no experience with Docker" still counts as Docker ([#17](https://github.com/SAMS50/AI-Resume-Screener/issues/17)).
- Scoring and retrieval compare words, not meaning.
- Gemini sees only the retrieved passages and can miss other parts of the resume.
- Verification also compares words, so a wrong claim can pass. The overview and advice get lighter checks.
- The prompt injection filter catches common wording only ([#18](https://github.com/SAMS50/AI-Resume-Screener/issues/18)).
- Scanned or image-only PDFs are not supported.
- Usage limits are kept in memory and reset on restart.
