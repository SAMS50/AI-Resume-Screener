# Deployment

This page covers the hosted version on Render's free plan. Pushes to `main` are deployed automatically.

| Setting | Value |
|---|---|
| Start command | `uvicorn rolefit.main:app --app-dir src --host 0.0.0.0 --port $PORT --no-access-log` |
| `AI_ANALYSIS_ENABLED` | `true` to offer AI feedback, otherwise `false` |
| `GEMINI_API_KEY` | Set in the Render dashboard, never in the repository |
| `RATE_LIMIT_PER_MINUTE` | `120`, because visitors behind Render's proxy share one limit |

Until version 1.1 the module was `app.main:app`, so a service configured in the Render dashboard needs the new start command. `render.yaml` holds the same settings for services managed by a Blueprint.

If the new version fails its health check, Render keeps the previous one running.

## AI feedback

When it is enabled, every visitor who accepts the disclosure can use it. All visitors share `AI_DAILY_LIMIT`. The app cannot check whether a resume is fictional, and Google's free tier forbids personal information, so the disclosure asks visitors to confirm it.
