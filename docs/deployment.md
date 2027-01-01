# Deployment

RoleFit runs on Render's free plan and Gemini's free tier. It needs no database.

| Setting | Value |
|---|---|
| Start command | `uvicorn rolefit.main:app --app-dir src --host 0.0.0.0 --port $PORT --no-access-log` |
| `AI_ANALYSIS_ENABLED` | `true` |
| `GEMINI_API_KEY` | Secret, from a Google project without billing |
| `RATE_LIMIT_PER_MINUTE` | `120`, because visitors behind Render's proxy share one limit |

Until version 1.1 the module was `app.main:app`, so a service configured in the Render dashboard needs the new start command. `render.yaml` holds the same settings for services managed by a Blueprint.

If the new version fails its health check, Render keeps the previous one running. Set `AI_ANALYSIS_ENABLED=false` to turn AI off.

## What Gemini receives

Skill names and rounded scores, never a resume or a job description. See [AI feedback](architecture.md#ai-feedback) for the payload and how it relates to Google's terms. Visitors confirm their age and region before using it. RoleFit does not check either.

## Limits

`AI_DAILY_LIMIT` allows 20 analyses a day for all visitors together. The count is in memory and starts again after a restart. That is acceptable only because a project without billing cannot cause costs: Google refuses calls beyond its own limits. In both cases visitors get the standard result with a note.
