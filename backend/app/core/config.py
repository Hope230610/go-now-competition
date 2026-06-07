"""Application settings — Pydantic Settings for Go Now backend."""

from functools import lru_cache

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # Database
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/go_now"

    # Connection pool
    DB_POOL_SIZE: int = 5
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_RECYCLE: int = 1800
    DB_POOL_PRE_PING: bool = True

    # AI — Gemini (original)
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.0-flash"

    # AI — OpenAI-compatible (DeepSeek / Volcengine / etc.)
    AI_API_KEY: str = ""
    AI_MODEL: str = ""
    AI_API_BASE_URL: str = ""
    AI_PROVIDER: str = "gemini"  # "gemini" | "openai_compatible"
    AI_TIMEOUT_SECONDS: float = 30.0
    AI_MAX_RETRIES: int = 3
    AI_RETRY_MIN_WAIT: int = 1
    AI_RETRY_MAX_WAIT: int = 10

    # Session budget — max LLM calls per session (economic safety)
    SESSION_BUDGET: int = 10

    # CORS
    CORS_ORIGINS: list[str] = [
        "http://localhost:3000",
        "http://localhost:3001",
        "http://localhost:5173",
        "http://127.0.0.1:3000",
        "http://127.0.0.1:3001",
        "http://127.0.0.1:5173",
    ]

    # App
    APP_NAME: str = "Go Now API"
    APP_VERSION: str = "0.2.0"
    DEBUG: bool = False

    # Spec versioning
    SPEC_VERSION: str = "v1"
    RUNTIME_VERSION: str = "0.2.0"

    # Validation limits
    MAX_PROMPT_LENGTH: int = 10000
    MAX_REQUEST_BODY_SIZE: int = 50000

    # Governance enforcement
    GOVERNANCE_ENFORCEMENT_ENABLED: bool = False
    CAPABILITY_STATE_TTL_HOURS: int = 24

    # POI — Amap (read by POIConfig, declared here to avoid extra-forbidden on shared .env)
    AMAP_API_KEY: str = ""

    # Feature flags — Behavioral Experiment Runtime v1
    EXPERIMENT_ATTRIBUTION_ENABLED: bool = False  # Phase 1: exposure records + attribution
    BEHAVIORAL_LEARNING_ANALYSIS: bool = False     # Phase 2: state-stratified analysis
    LEARNING_REPORT_GENERATION: bool = False        # Phase 3: report generation
    GOVERNED_POLICY_RECOMMENDATION: bool = False    # Phase 4: policy recommendations

    # Feature flags — Action Intelligence Engine v1
    ACTION_INTELLIGENCE_ENABLED: bool = False

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


@lru_cache
def get_settings() -> Settings:
    return Settings()
