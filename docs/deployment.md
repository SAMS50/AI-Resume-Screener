# Deployment

RoleFit is meant to run locally. This page covers the optional hosted version on Render's free plan, which offers the standard analysis without AI feedback.

| Setting | Value |
|---|---|
| Start command | `uvicorn rolefit.main:app --app-dir src --host 0.0.0.0 --port $PORT --no-access-log` |
| `AI_ANALYSIS_ENABLED` | `false` |
| `RATE_LIMIT_PER_MINUTE` | `120`, because visitors behind Render's proxy share one limit |

Until version 1.1 the module was `app.main:app`, so a service configured in the Render dashboard needs the new start command. `render.yaml` holds the same settings for services managed by a Blueprint.

If the new version fails its health check, Render keeps the previous one running.

## AI feedback

AI feedback answers only requests from the computer that runs the app, so visitors of a hosted version never see it, even if a key is set. They could submit real resumes, which Google's free tier forbids.
