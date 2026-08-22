from app.config import Settings


def test_render_postgres_url_is_normalized(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgres://reroute:secret@dpg-abc123-a.oregon-postgres.render.com:5432/reroute_db",
    )
    settings = Settings(_env_file=None)
    url = settings.resolved_database_url
    assert url.startswith("postgresql+psycopg://")
    assert "sslmode=require" in url
    assert "dpg-abc123-a.oregon-postgres.render.com" in url


def test_sqlalchemy_postgres_url_passthrough(monkeypatch):
    monkeypatch.setenv(
        "DATABASE_URL",
        "postgresql+psycopg://reroute:secret@localhost:5432/reroute_db",
    )
    settings = Settings(_env_file=None)
    assert settings.resolved_database_url.startswith("postgresql+psycopg://")
    assert "sslmode=" not in settings.resolved_database_url
