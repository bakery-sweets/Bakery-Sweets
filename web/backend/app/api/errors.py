from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.core.exceptions import (
    AppError,
    BadRequestError,
    ForbiddenError,
    NotFoundError,
    UnauthorizedError,
)

# Ánh xạ lỗi nghiệp vụ -> mã HTTP (chỉ tầng API mới biết đến HTTP)
STATUS_CODES = {
    BadRequestError: 400,
    UnauthorizedError: 401,
    ForbiddenError: 403,
    NotFoundError: 404,
}

def register_exception_handlers(app: FastAPI) -> None:
    """Đăng ký handler đổi mọi lỗi nghiệp vụ `AppError` thành HTTP response."""
    @app.exception_handler(AppError)
    async def handle_app_error(request: Request, exc: AppError):
        """Trả JSON `{detail, code}` với mã HTTP theo `STATUS_CODES` (lỗi lạ thì 500)."""
        # Giữ định dạng {"detail": ...} giống HTTPException để client không phải đổi cách đọc lỗi
        status_code = next((code for cls, code in STATUS_CODES.items() if isinstance(exc, cls)), 500)
        content = {"detail": exc.detail}
        if exc.code:
            content["code"] = exc.code
        return JSONResponse(status_code=status_code, content=content)
