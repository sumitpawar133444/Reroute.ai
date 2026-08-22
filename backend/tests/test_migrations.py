import os
import subprocess
from pathlib import Path

from sqlalchemy import create_engine, inspect


def test_tenant_migration_upgrade_and_downgrade(tmp_path: Path):
    database_url = f"sqlite:///{(tmp_path / 'migration.db').as_posix()}"
    env = os.environ.copy()
    env["DATABASE_URL"] = database_url
    root = Path(__file__).parents[1]

    subprocess.run(
        ["uv", "run", "alembic", "-c", "alembic.ini", "upgrade", "head"],
        cwd=root,
        env=env,
        check=True,
    )
    engine = create_engine(database_url)
    try:
        columns = {column["name"] for column in inspect(engine).get_columns("shipments")}
        assert "org_id" in columns
        indexes = {index["name"] for index in inspect(engine).get_indexes("shipments")}
        assert "ix_shipments_org_id" in indexes
    finally:
        engine.dispose()

    subprocess.run(
        ["uv", "run", "alembic", "-c", "alembic.ini", "downgrade", "base"],
        cwd=root,
        env=env,
        check=True,
    )
    engine = create_engine(database_url)
    try:
        assert "shipments" not in inspect(engine).get_table_names()
    finally:
        engine.dispose()
