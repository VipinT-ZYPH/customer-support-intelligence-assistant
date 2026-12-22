"""Custom domain exceptions for clean error handling."""


class AppError(Exception):
    """Base exception for application errors."""

    def __init__(self, message: str, status_code: int = 500) -> None:
        super().__init__(message)
        self.message = message
        self.status_code = status_code


class IngestionError(AppError):
    """Raised when document ingestion fails critically."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=400)


class VectorStoreError(AppError):
    """Raised when vector database operations fail."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


class RetrievalError(AppError):
    """Raised when retrieval cannot be completed."""

    def __init__(self, message: str) -> None:
        super().__init__(message, status_code=500)


class LLMServiceError(AppError):
    """Raised when LLM generation fails or the provider is unavailable."""

    def __init__(self, message: str, status_code: int = 503) -> None:
        super().__init__(message, status_code=status_code)


class EvaluationError(AppError):
    """Raised when evaluation dataset loading or execution fails."""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message, status_code=status_code)
