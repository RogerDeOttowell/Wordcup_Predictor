"""
令牌桶速率限制器
防止 CPU 密集型端点被恶意调用耗尽资源

使用方式:
    from middleware import rate_limit

    @router.post("/simulate", dependencies=[Depends(rate_limit(5, 60))])
    async def simulate():
        ...

    # 表示: 每 60 秒最多 5 次请求（按客户端 IP）
"""
import time
import logging
from fastapi import Request
from middleware.errors import AppError

logger = logging.getLogger(__name__)


class RateLimitError(AppError):
    """请求频率超限"""

    def __init__(self, retry_after: int):
        super().__init__(
            message=f"请求过于频繁，请 {retry_after} 秒后重试",
            code="RATE_LIMITED",
            status_code=429,
            details={"retry_after_seconds": retry_after},
        )


class TokenBucket:
    """令牌桶算法"""

    def __init__(self, capacity: int, refill_period: float):
        self.capacity = capacity
        self.refill_period = refill_period  # 补充全部令牌所需秒数
        self.tokens = float(capacity)
        self.last_refill = time.monotonic()

    def consume(self) -> bool:
        """尝试消费一个令牌，返回是否成功"""
        now = time.monotonic()
        elapsed = now - self.last_refill
        # 补充令牌
        self.tokens = min(
            self.capacity,
            self.tokens + elapsed * (self.capacity / self.refill_period),
        )
        self.last_refill = now

        if self.tokens >= 1.0:
            self.tokens -= 1.0
            return True
        return False

    @property
    def retry_after(self) -> int:
        """距离下一个可用令牌的秒数"""
        if self.tokens >= 1.0:
            return 0
        needed = 1.0 - self.tokens
        return int(needed * (self.refill_period / self.capacity)) + 1


class RateLimiter:
    """
    按客户端 IP 的速率限制器
    自动清理过期桶，防止内存泄漏
    """

    def __init__(self, capacity: int, period: float):
        self.capacity = capacity
        self.period = period
        self._buckets: dict[str, TokenBucket] = {}
        self._last_cleanup = time.monotonic()

    def _get_client_ip(self, request: Request) -> str:
        """获取客户端真实 IP（支持反向代理）"""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _cleanup(self):
        """定期清理过期桶（每5分钟）"""
        now = time.monotonic()
        if now - self._last_cleanup > 300:
            cutoff = now - self.period * 2
            expired = [
                ip for ip, bucket in self._buckets.items()
                if bucket.last_refill < cutoff
            ]
            for ip in expired:
                del self._buckets[ip]
            self._last_cleanup = now

    async def __call__(self, request: Request):
        """FastAPI 依赖入口"""
        self._cleanup()
        client_ip = self._get_client_ip(request)

        if client_ip not in self._buckets:
            self._buckets[client_ip] = TokenBucket(self.capacity, self.period)

        bucket = self._buckets[client_ip]

        if not bucket.consume():
            retry = bucket.retry_after
            logger.warning(
                f"[RATE_LIMITED] {request.method} {request.url.path} "
                f"from {client_ip} - retry after {retry}s"
            )
            raise RateLimitError(retry)


def rate_limit(max_requests: int, period_seconds: float) -> RateLimiter:
    """
    创建速率限制依赖

    参数:
        max_requests: 时间窗口内最大请求数
        period_seconds: 时间窗口（秒）

    示例:
        rate_limit(5, 60)  → 每分钟最多 5 次
        rate_limit(10, 60) → 每分钟最多 10 次
    """
    return RateLimiter(max_requests, period_seconds)
