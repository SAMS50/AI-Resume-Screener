# Deployment

The live demo runs on Render's free plan. AI analysis of visitors' resumes is off, and the workspace offers a recorded Gemini answer about a fictional resume instead. That needs no API key, no database and no network access.

## Start command

```bash
uvicorn rolefit.main:app --app-dir src --host 0.0.0.0 --port $PORT --no-access-log
```

Until version 1.1 the module was `app.main:app`, so a service configured in the Render dashboard needs the new command before it deploys this version. `render.yaml` holds the same settings for services managed by a Blueprint.

If a deployment fails its health check, Render keeps the previous version running. A finished deployment can be rolled back in the dashboard.

## Client addresses

With `TRUSTED_PROXY_HOPS=0`, visitors behind Render's proxy share one rate limit, so `RATE_LIMIT_PER_MINUTE` is set to 120. Render does not document how many proxies extend `X-Forwarded-For`, so measure it:

1. Set `TRUSTED_PROXY_HOPS=1` and `RATE_LIMIT_PER_MINUTE=30`.
2. Send 40 requests to `/api/analyze/sample` within a minute, each with a different made-up `X-Forwarded-For`. The last ones must return 429.
3. Raise the value by one and repeat. When all 40 succeed, the value is too high, because clients can choose their own address.
4. Keep the highest value that still returned 429, and check that a second network is not blocked at the same time.

## Turning on live AI analysis

Every condition matters:

1. **Billing.** Google's terms require a project with active billing to offer the API to users in the EEA, Switzerland or the UK, and forbid personal information without it. Check the project that owns the key, then set `GEMINI_BILLING_CONFIRMED=true`.
2. **Database.** Set `DATABASE_URL` to a PostgreSQL database. It stores one number per day, the count of AI analyses, and nothing about resumes or visitors. The table is created on first use. Render deletes free PostgreSQL databases after 30 days, and its free disk is cleared on every restart, so use a database that lasts, such as Neon.
3. **Client addresses.** Set `TRUSTED_PROXY_HOPS` as above. Otherwise all visitors share the limit per visitor.
4. **Limits.** `AI_DAILY_LIMIT` caps all analyses per UTC day and `AI_DAILY_LIMIT_PER_CLIENT` those of one address. Each analysis makes up to three calls. Set a budget alert in Google Cloud as well.
5. **Key.** Restrict the key to the Gemini API, and store `GEMINI_API_KEY` and `DATABASE_URL` as secret environment variables.
6. Set `AI_ANALYSIS_ENABLED=true`.

If any condition for the key, billing or database is missing, visitors get the standard analysis. Set `AI_ANALYSIS_ENABLED=false` to turn live analysis off at once.

Google requires users to be 18 or older, which the consent text asks them to confirm.
