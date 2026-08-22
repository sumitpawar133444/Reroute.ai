# Repository learnings

This file stores concise, repository-specific discoveries for future coding sessions. Add only durable findings: symptom, root cause, fix, and verification.

## 2026-08-23

- **Light-theme page-switch bars:** `.skeleton` used a hardcoded dark gradient (`#1a2430`), so Execution/Overview loaders rendered as thick black lines on the light desk. Skeletons now use `--panel-2` / `--line` and card-height placeholders.
- **Blank scroll under the app shell:** `.app` was `height: 100vh` while `html/body` could still scroll, exposing empty `--bg` below the grid. `body:has(.app)` is `overflow: hidden` and the main pane is the only scroller.
- **Last sync N/A:** Connector rows were seeded without `last_heartbeat`, and the header used the first connector with a pulse. Dashboard now returns `last_sync` as max(connector heartbeat, latest audit) with a server-now fallback; identity backfills null heartbeats.
- **Incident lifecycle “current” step in light theme:** `.life-step.current` used `color: var(--text)` on a dark `#152422` fill, so the active stage was nearly invisible. Current step now uses accent fill with dark text.

## 2026-08-22 `psycopg.extras.execute_values` belongs to psycopg2 and is not available in psycopg 3. Use `from psycopg import sql`, compose table/column identifiers with `sql.Identifier`, and call `cursor.executemany()` with `%s` placeholders. Verified with the project `.venv` and psycopg 3.3.x.
- **Psycopg connection URLs:** `psycopg.connect()` accepts a libpq connection string positionally; `dsn=` is interpreted as an invalid libpq option. SQLAlchemy's `postgresql+psycopg://...` URL must be normalized to `postgresql://...` when connecting directly with psycopg.
- **Schema lifecycle:** This application historically used `Base.metadata.create_all()` in `app.db.init_db()` for SQLite/local bootstrap. PostgreSQL is now intended to be managed by Alembic. Run migrations before loading data or starting a PostgreSQL API instance.
- **Alembic baseline:** Migration generation must be done against metadata matching the current models. Organization-scope model changes require a reviewed migration/backfill before non-null `org_id` foreign keys are enforced. Check `alembic heads` and `git status` before regenerating or deleting revisions.
- **Concurrent working-tree changes:** The repository may contain uncommitted feature work (including organization scope and chat endpoints). Inspect `git status` and `git diff` before modifying nearby files; preserve unrelated changes.
- **Current repository state check:** `backend/load_dump.py` is not currently present in the working tree even though README instructions reference it. Confirm the importer exists before running the documented dump command; do not recreate or delete it without checking concurrent work.
- **Migration test on Windows:** The current `tests/test_migrations.py` can upgrade successfully but its downgrade subprocess calls bare `alembic` from the repository root and fails with `WinError 2` when the venv's Scripts directory is not on PATH. Prefer `python -m alembic` or an absolute venv executable in subprocess-based tests.
