# Alembic migrations

Run these commands from `backend/` with the project virtual environment.

## Create or update the schema

```powershell
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic upgrade head
```

## Generate a migration after changing models

```powershell
uv run --python ..\.venv\Scripts\python.exe -- python -m alembic revision --autogenerate -m "describe change"
```

Review the generated migration before applying it.

## Reset an existing PostgreSQL database

Stop the API first. The database must be empty before applying the initial
migration if it was previously created outside Alembic. Drop the `public`
schema with a PostgreSQL client, then run `upgrade head`.

The application reads `DATABASE_URL` from `.env` or the environment. Alembic
uses the same URL and supports the SQLAlchemy `postgresql+psycopg://` form.
