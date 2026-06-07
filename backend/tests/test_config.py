"""Unit tests for app/core/config.py."""

from app.core.config import Settings, get_settings


def test_settings_defaults():
    s = Settings()
    # Verify types and structure (actual values come from .env or defaults)
    assert isinstance(s.DATABASE_URL, str)
    assert isinstance(s.GEMINI_MODEL, str)
    assert isinstance(s.APP_NAME, str)
    assert isinstance(s.APP_VERSION, str)
    assert isinstance(s.DEBUG, bool)
    assert isinstance(s.GEMINI_API_KEY, str)
    assert isinstance(s.CORS_ORIGINS, list)


def test_settings_env_override(monkeypatch):
    monkeypatch.setenv("GEMINI_API_KEY", "test-key")
    monkeypatch.setenv("GEMINI_MODEL", "gemini-pro")
    monkeypatch.setenv("DEBUG", "true")
    monkeypatch.setenv("APP_NAME", "Test API")
    monkeypatch.setenv("DATABASE_URL", "postgresql+asyncpg://test:test@localhost/test")

    s = Settings()
    assert s.GEMINI_API_KEY == "test-key"
    assert s.GEMINI_MODEL == "gemini-pro"
    assert s.DEBUG is True
    assert s.APP_NAME == "Test API"
    assert s.DATABASE_URL == "postgresql+asyncpg://test:test@localhost/test"


def test_settings_cors_origins_default():
    s = Settings()
    assert isinstance(s.CORS_ORIGINS, list)
    assert len(s.CORS_ORIGINS) > 0


def test_get_settings_returns_same_instance():
    get_settings.cache_clear()
    s1 = get_settings()
    s2 = get_settings()
    assert s1 is s2


def test_settings_model_config():
    assert "env_file" in Settings.model_config
    assert Settings.model_config["env_file"] == ".env"
