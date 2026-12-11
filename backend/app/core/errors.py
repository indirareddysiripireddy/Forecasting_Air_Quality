import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError, ResponseValidationError
from fastapi.responses import JSONResponse
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from starlette.exceptions import HTTPException

from app.ml.policy import MLUnavailable
from app.services.providers.types import ProviderError

logger = logging.getLogger("aerosense")


class APIError(Exception):
    def __init__(self, status: int, code: str, message: str):
        self.status, self.code, self.message = status, code, message


def error_response(request, status, code, message, details=None, headers=None):
    return JSONResponse(
        status_code=status,
        headers=headers,
        content={
            "error": {"code": code, "message": message, "details": details or []},
            "request_id": getattr(request.state, "request_id", "unknown"),
        },
    )


def install_handlers(app: FastAPI):
    @app.exception_handler(MLUnavailable)
    async def ml_unavailable(request: Request, exc: MLUnavailable):
        return error_response(request, 503, exc.code, exc.message)

    @app.exception_handler(ProviderError)
    async def provider_error(request: Request, exc: ProviderError):
        headers = {"Retry-After": str(max(1, int(exc.retry_after)))} if exc.retry_after else None
        return error_response(request, 503, exc.code, exc.message, headers=headers)

    @app.exception_handler(APIError)
    async def domain_error(request: Request, exc: APIError):
        return error_response(request, exc.status, exc.code, exc.message)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Pydantic input/ctx can contain secrets or attacker-controlled content.
        details = [
            {"field": ".".join(map(str, e["loc"])), "message": e["type"]} for e in exc.errors()
        ]
        return error_response(request, 422, "VALIDATION_ERROR", "Invalid request", details)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        codes = {401: "UNAUTHORIZED", 403: "FORBIDDEN", 404: "NOT_FOUND", 405: "METHOD_NOT_ALLOWED"}
        return error_response(
            request,
            exc.status_code,
            codes.get(exc.status_code, "HTTP_ERROR"),
            "Request could not be completed",
            headers=exc.headers,
        )

    @app.exception_handler(IntegrityError)
    async def conflict(request: Request, exc: IntegrityError):
        return error_response(request, 409, "CONFLICT", "Resource conflicts with existing data")

    @app.exception_handler(SQLAlchemyError)
    async def database_error(request: Request, exc: SQLAlchemyError):
        logger.error(
            "database_failure",
            extra={"request_id": request.state.request_id, "error_type": type(exc).__name__},
        )
        return error_response(request, 503, "DATABASE_UNAVAILABLE", "Database is unavailable")

    @app.exception_handler(ResponseValidationError)
    @app.exception_handler(Exception)
    async def unexpected(request: Request, exc: Exception):
        logger.error(
            "internal_failure",
            extra={"request_id": request.state.request_id, "error_type": type(exc).__name__},
        )
        return error_response(request, 500, "INTERNAL_ERROR", "An internal error occurred")
