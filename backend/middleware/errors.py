"""
统一错误处理中间件
定义业务异常类型 + 全局异常处理器，标准化 API 错误响应格式

错误响应格式:
{
    "success": false,
    "error": {
        "code": "NOT_FOUND",
        "message": "球队 'xxx' 未找到",
        "details": null
    }
}

错误码规范:
- NOT_FOUND: 资源不存在 (404)
- VALIDATION_ERROR: 参数校验失败 (422)
- COLLECTOR_ERROR: 数据采集失败 (502/504)
- PREDICTION_ERROR: 预测引擎错误 (503)
- INTERNAL_ERROR: 未预期的内部错误 (500)
"""
import logging
import traceback
from datetime import datetime
from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger(__name__)


# ==================== 业务异常基类 ====================


class AppError(Exception):
    """
    应用级异常基类
    所有业务异常都应继承此类
    """

    def __init__(
        self,
        message: str,
        code: str = "APP_ERROR",
        status_code: int = 500,
        details: Any = None,
    ):
        self.message = message
        self.code = code
        self.status_code = status_code
        self.details = details
        super().__init__(message)

    def to_response(self) -> dict:
        """转换为标准错误响应"""
        return {
            "success": False,
            "error": {
                "code": self.code,
                "message": self.message,
                "details": self.details,
            },
        }


class NotFoundError(AppError):
    """资源不存在"""

    def __init__(self, resource: str, identifier: str, details: Any = None):
        super().__init__(
            message=f"{resource} '{identifier}' 未找到",
            code="NOT_FOUND",
            status_code=404,
            details=details,
        )
        self.resource = resource
        self.identifier = identifier


class ValidationError(AppError):
    """参数校验失败"""

    def __init__(self, message: str, details: Any = None):
        super().__init__(
            message=message,
            code="VALIDATION_ERROR",
            status_code=422,
            details=details,
        )


class CollectorError(AppError):
    """数据采集错误"""

    def __init__(self, collector: str, message: str, details: Any = None):
        super().__init__(
            message=f"采集器 [{collector}] 失败: {message}",
            code="COLLECTOR_ERROR",
            status_code=502,
            details={"collector": collector, **(details or {})},
        )
        self.collector = collector


class PredictionError(AppError):
    """预测引擎错误"""

    def __init__(self, message: str, details: Any = None):
        super().__init__(
            message=f"预测引擎错误: {message}",
            code="PREDICTION_ERROR",
            status_code=503,
            details=details,
        )


class DataError(AppError):
    """数据异常（数据库、文件等）"""

    def __init__(self, message: str, details: Any = None):
        super().__init__(
            message=message,
            code="DATA_ERROR",
            status_code=500,
            details=details,
        )


# ==================== 全局异常处理器 ====================


def register_exception_handlers(app: FastAPI):
    """
    注册全局异常处理器
    在 main.py 中调用: register_exception_handlers(app)
    """

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        """处理所有业务异常"""
        logger.warning(
            f"[{exc.code}] {request.method} {request.url.path} - {exc.message}"
        )
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_response(),
        )

    @app.exception_handler(StarletteHTTPException)
    async def http_exception_handler(request: Request, exc: StarletteHTTPException):
        """处理 FastAPI 内置 HTTPException"""
        # 将 HTTPException 转换为统一格式
        code_map = {
            400: "BAD_REQUEST",
            401: "UNAUTHORIZED",
            403: "FORBIDDEN",
            404: "NOT_FOUND",
            405: "METHOD_NOT_ALLOWED",
            408: "REQUEST_TIMEOUT",
            429: "RATE_LIMITED",
            500: "INTERNAL_ERROR",
            502: "BAD_GATEWAY",
            503: "SERVICE_UNAVAILABLE",
            504: "GATEWAY_TIMEOUT",
        }
        code = code_map.get(exc.status_code, "HTTP_ERROR")

        # 提取 detail 消息
        if isinstance(exc.detail, dict):
            message = exc.detail.get("detail", str(exc.detail))
        else:
            message = str(exc.detail)

        logger.warning(
            f"[{code}] {request.method} {request.url.path} - {message}"
        )

        return JSONResponse(
            status_code=exc.status_code,
            content={
                "success": False,
                "error": {
                    "code": code,
                    "message": message,
                    "details": None,
                },
            },
        )

    @app.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request, exc: RequestValidationError
    ):
        """处理 Pydantic 参数校验错误（自动422）"""
        errors = []
        for err in exc.errors():
            loc = ".".join(str(x) for x in err.get("loc", []))
            msg = err.get("msg", "校验失败")
            errors.append({"field": loc, "message": msg})

        logger.warning(
            f"[VALIDATION_ERROR] {request.method} {request.url.path} - {errors}"
        )

        return JSONResponse(
            status_code=422,
            content={
                "success": False,
                "error": {
                    "code": "VALIDATION_ERROR",
                    "message": "请求参数校验失败",
                    "details": errors,
                },
            },
        )

    @app.exception_handler(Exception)
    async def unhandled_error_handler(request: Request, exc: Exception):
        """处理所有未捕获的异常（兜底）"""
        error_msg = str(exc)
        tb = traceback.format_exc()

        # 记录完整堆栈到日志
        logger.error(
            f"[INTERNAL_ERROR] {request.method} {request.url.path} - {error_msg}\n{tb}"
        )

        # 生产环境不暴露内部错误细节
        return JSONResponse(
            status_code=500,
            content={
                "success": False,
                "error": {
                    "code": "INTERNAL_ERROR",
                    "message": "服务内部错误",
                    "details": error_msg if _is_debug_mode() else None,
                },
            },
        )

    logger.info("全局异常处理器已注册")


def _is_debug_mode() -> bool:
    """检查是否为调试模式"""
    try:
        from config import settings
        return settings.debug
    except Exception:
        return False
