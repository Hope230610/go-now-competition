"""Custom exceptions for Go Now backend."""


class GoNowException(Exception):
    """Base exception for the Go Now application."""

    def __init__(
        self,
        message: str,
        code: str = "INTERNAL_ERROR",
        status_code: int = 500,
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        super().__init__(message)


class SessionNotFoundError(GoNowException):
    def __init__(self, session_id: str):
        super().__init__(
            f"Session {session_id} not found",
            code="SESSION_NOT_FOUND",
            status_code=404,
        )


class AIAnalysisError(GoNowException):
    def __init__(self, message: str = "AI emotion analysis failed"):
        super().__init__(message, code="AI_ANALYSIS_ERROR", status_code=502)


class AIRecommendationError(GoNowException):
    def __init__(self, message: str = "AI recommendation generation failed"):
        super().__init__(message, code="AI_RECOMMENDATION_ERROR", status_code=502)


class AISchemaError(GoNowException):
    def __init__(self, message: str = "AI output schema validation failed"):
        super().__init__(message, code="AI_SCHEMA_ERROR", status_code=502)


class ValidationError(GoNowException):
    def __init__(self, message: str = "Invalid request input"):
        super().__init__(message, code="VALIDATION_ERROR", status_code=422)


class NotFoundError(GoNowException):
    def __init__(self, message: str = "Resource not found"):
        super().__init__(message, code="NOT_FOUND", status_code=404)


class BudgetExceeded(GoNowException):
    def __init__(self, message: str = "Session LLM budget exceeded"):
        super().__init__(message, code="BUDGET_EXCEEDED", status_code=429)
