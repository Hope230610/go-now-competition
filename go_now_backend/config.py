from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ---------- 应用 ----------
    APP_NAME: str = "Go Now API"
    DEBUG: bool = False

    # ---------- 数据库 ----------
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/go_now"

    # ---------- AI ----------
    GEMINI_API_KEY: str = ""
    GEMINI_MODEL: str = "gemini-2.5-flash"
    AI_TIMEOUT: int = 30
    AI_MAX_RETRIES: int = 2

    model_config = {"env_file": ".env", "env_file_encoding": "utf-8"}


settings = Settings()
