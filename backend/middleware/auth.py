"""
API Key 认证中间件
保护管理端点（采集器、调度器），公开端点无需认证

使用方式:
    from middleware import require_admin

    @router.post("/run-all", dependencies=[require_admin])
    async def run_all():
        ...
"""
import logging
from fastapi import Request, Security
from fastapi.security import APIKeyHeader
from config import settings
from middleware.errors import AppError

logger = logging.getLogger(__name__)

# API Key 从 X-API-Key 请求头读取
_api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


class UnauthorizedError(AppError):
    """认证失败"""

    def __init__(self, message: str = "未授权访问"):
        super().__init__(
            message=message,
            code="UNAUTHORIZED",
            status_code=401,
        )


async def require_admin(request: Request, api_key: str = Security(_api_key_header)):
    """
    FastAPI 依赖: 验证 API Key
    - 未配置 api_key 时跳过校验（向后兼容开发环境）
    - 配置了 api_key 后必须提供正确的 X-API-Key 头
    """
    configured_key = settings.api_key

    # 未配置 Key → 跳过校验（开发模式）
    if not configured_key:
        return

    # 未提供 Key
    if not api_key:
        logger.warning(
            f"[UNAUTHORIZED] {request.method} {request.url.path} - 缺少 API Key"
        )
        raise UnauthorizedError("缺少 API Key，请在请求头中提供 X-API-Key")

    # Key 不匹配
    if api_key != configured_key:
        logger.warning(
            f"[UNAUTHORIZED] {request.method} {request.url.path} - API Key 无效"
        )
        raise UnauthorizedError("API Key 无效")
