"""Custom exception hierarchy."""

from __future__ import annotations

from typing import Any


class AppException(Exception):
    status_code: int = 500
    code: str = "internal_error"
    message: str = "An unexpected error occurred."

    def __init__(
        self,
        message: str | None = None,
        *,
        code: str | None = None,
        status_code: int | None = None,
        details: dict[str, Any] | None = None,
    ) -> None:
        self.message = message or self.message
        self.code = code or self.code
        self.status_code = status_code or self.status_code
        self.details = details or {}
        super().__init__(self.message)

    def to_dict(self) -> dict[str, Any]:
        return {"error": {"code": self.code, "message": self.message, "details": self.details}}


class NotFoundError(AppException):
    status_code = 404
    code = "not_found"
    message = "The requested resource was not found."


class AuthenticationError(AppException):
    status_code = 401
    code = "authentication_error"
    message = "Missing or invalid credentials."


class ValidationError(AppException):
    status_code = 422
    code = "validation_error"
    message = "The request payload is invalid."


class RateLimitError(AppException):
    status_code = 429
    code = "rate_limit_exceeded"
    message = "Rate limit exceeded. Please retry later."


class UnsupportedFileTypeError(AppException):
    status_code = 415
    code = "unsupported_file_type"
    message = "The uploaded file type is not supported."


class DocumentProcessingError(AppException):
    status_code = 422
    code = "document_processing_error"
    message = "The document could not be processed."


class ExtractionError(AppException):
    status_code = 502
    code = "extraction_error"
    message = "AI field extraction failed."


class DuplicateInvoiceError(AppException):
    status_code = 409
    code = "duplicate_invoice"
    message = "A matching invoice already exists."
