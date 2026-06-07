"""Unit tests for app/core/exceptions.py."""

from app.core.exceptions import (
    GoNowException,
    SessionNotFoundError,
    AIAnalysisError,
    AIRecommendationError,
    AISchemaError,
)


def test_gonow_exception_defaults():
    exc = GoNowException("test error")
    assert exc.message == "test error"
    assert exc.code == "INTERNAL_ERROR"
    assert exc.status_code == 500
    assert str(exc) == "test error"


def test_gonow_exception_custom():
    exc = GoNowException("custom", code="CUSTOM_CODE", status_code=418)
    assert exc.message == "custom"
    assert exc.code == "CUSTOM_CODE"
    assert exc.status_code == 418


def test_session_not_found_error():
    exc = SessionNotFoundError("abc-123")
    assert "abc-123" in exc.message
    assert exc.code == "SESSION_NOT_FOUND"
    assert exc.status_code == 404


def test_ai_analysis_error_default():
    exc = AIAnalysisError()
    assert exc.message == "AI emotion analysis failed"
    assert exc.code == "AI_ANALYSIS_ERROR"
    assert exc.status_code == 502


def test_ai_analysis_error_custom():
    exc = AIAnalysisError("custom msg")
    assert exc.message == "custom msg"


def test_ai_recommendation_error_default():
    exc = AIRecommendationError()
    assert exc.message == "AI recommendation generation failed"
    assert exc.code == "AI_RECOMMENDATION_ERROR"
    assert exc.status_code == 502


def test_ai_recommendation_error_custom():
    exc = AIRecommendationError("custom msg")
    assert exc.message == "custom msg"


def test_ai_schema_error_default():
    exc = AISchemaError()
    assert exc.message == "AI output schema validation failed"
    assert exc.code == "AI_SCHEMA_ERROR"
    assert exc.status_code == 502


def test_ai_schema_error_custom():
    exc = AISchemaError("custom msg")
    assert exc.message == "custom msg"


def test_exception_inheritance():
    assert issubclass(SessionNotFoundError, GoNowException)
    assert issubclass(AIAnalysisError, GoNowException)
    assert issubclass(AIRecommendationError, GoNowException)
    assert issubclass(AISchemaError, GoNowException)
    assert issubclass(GoNowException, Exception)

    assert not issubclass(SessionNotFoundError, AIAnalysisError)
    assert not issubclass(AIAnalysisError, AIRecommendationError)
