# Accounts and database

RoleFit runs without a database. Setting `DATABASE_URL` adds accounts, stored job descriptions and a daily AI limit that survives restarts.

| Table | Contents |
|---|---|
| `users` | Email, Argon2id password hash, role and session version |
| `job_descriptions` | Owner, title, description and whether it is published |
| `daily_ai_usage` | Number of AI analyses per UTC day |

Resumes and screening results are never stored.

## Local setup

Copy `.env.example` to `.env` and set:

```bash
DATABASE_URL=sqlite:///rolefit.db
JWT_SECRET=          # at least 32 random characters
COOKIE_SECURE=false  # only for plain HTTP on your own computer
```

Then create the tables:

```powershell
.\.venv\Scripts\python.exe -m alembic upgrade head
```

## Create an administrator

```powershell
$env:PYTHONPATH = "src"
.\.venv\Scripts\python.exe -m rolefit.cli create-admin admin@example.com
```

The command asks for the password. It never promotes an existing account, because someone else could have registered that address.

## Change the schema

Edit `src/rolefit/models/`, then generate a migration and review it:

```bash
alembic revision --autogenerate -m "describe the change"
```

SQLite and PostgreSQL accept different defaults, so prefer `sa.false()` and `sa.func.now()` to generated literals. The tests fail when the models and migrations differ.

## Hosting

The live demo runs without accounts. A deployment with accounts needs:

1. A PostgreSQL database. `postgres://` and `postgresql://` URLs both work.
2. `DATABASE_URL` and `JWT_SECRET` as secret environment variables, with `COOKIE_SECURE` left at `true`.
3. `alembic upgrade head` before the new version starts.
4. The right `TRUSTED_PROXY_HOPS`, because sign-in limits depend on the [client address](architecture.md#rate-limiting-behind-a-proxy).

Changing `JWT_SECRET` signs everyone out.
