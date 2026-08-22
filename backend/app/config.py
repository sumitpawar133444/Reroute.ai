"""Application settings loaded from environment variables."""

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(REPO_ROOT / ".env", BACKEND_ROOT / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_env: str = "local"
    log_level: str = "INFO"
    database_url: str = "sqlite:///./data/reroute.db"
    data_source: str = "synthetic"

    llm_provider: str = "none"
    openai_api_key: str = "sk-proj-dummy-reroute-ai-replace-me"
    anthropic_api_key: str = "sk-ant-api03-dummy-reroute-ai-replace-me"
    openai_model: str = "gpt-4o-mini"
    anthropic_model: str = "claude-sonnet-4-6"

    max_budget_overhead: float = 75_000
    approval_cost_threshold: float = 50_000
    opt_weight_sla: float = 0.40
    opt_weight_cost: float = 0.25
    opt_weight_transit: float = 0.15
    opt_weight_priority: float = 0.10
    opt_weight_risk: float = 0.10
    allow_safety_stock_breach: bool = False

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"
    cors_origin_regex: str = r"https://([a-z0-9-]+\.)*vercel\.app"
    seed_on_start: bool = False
    auth_required: bool = False
    jwt_secret: str = "change-me-reroute-local-jwt-secret"
    jwt_expire_hours: int = 12
    demo_password: str = "RerouteDemo!2026"

    @property
    def cors_origin_list(self) -> list[str]:
        return [origin.strip() for origin in self.cors_origins.split(",") if origin.strip()]

    @property
    def cors_origin_regex_value(self) -> str | None:
        pattern = self.cors_origin_regex.strip()
        return pattern or None

    @staticmethod
    def normalize_database_url(url: str) -> str:
        """Accept Render/Heroku postgres:// URLs and SQLAlchemy postgresql+psycopg:// URLs."""
        if url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url.removeprefix("postgres://")
        elif url.startswith("postgresql://") and "+psycopg" not in url.split("://", 1)[0]:
            url = "postgresql+psycopg://" + url.removeprefix("postgresql://")
        if "render.com" in url and "sslmode=" not in url:
            url += ("&" if "?" in url else "?") + "sslmode=require"
        return url

    @staticmethod
    def is_usable_api_key(key: str) -> bool:
        if not key:
            return False
        lowered = key.lower()
        if any(marker in lowered for marker in ("dummy", "replace-me", "your-key", "changeme")):
            return False
        return key.startswith("sk-")

    @property
    def llm_configured(self) -> bool:
        provider = self.llm_provider.strip().lower()
        if provider == "anthropic":
            return self.is_usable_api_key(self.anthropic_api_key)
        if provider == "openai":
            return self.is_usable_api_key(self.openai_api_key)
        return False

    @property
    def active_llm_model(self) -> str | None:
        provider = self.llm_provider.strip().lower()
        if provider == "anthropic":
            return self.anthropic_model
        if provider == "openai":
            return self.openai_model
        return None

    @property
    def resolved_database_url(self) -> str:
        url = self.normalize_database_url(self.database_url)
        if url in {"sqlite:///:memory:", "sqlite://"}:
            return "sqlite:///:memory:"
        if url.startswith("sqlite:///"):
            raw_path = url.removeprefix("sqlite:///")
            path = Path(raw_path)
            if not path.is_absolute():
                path = (BACKEND_ROOT / path).resolve()
            path.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{path.as_posix()}"
        return url


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
