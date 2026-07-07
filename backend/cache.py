"""
可选 Redis 缓存层
多 worker 部署时共享预测结果缓存，单 worker 时退化为 no-op
"""
import json
import logging
import hashlib
from typing import Optional

logger = logging.getLogger(__name__)


class RedisCache:
    """Redis 缓存封装，未配置时所有操作返回 None"""

    def __init__(self, redis_url: str = ""):
        self._redis = None
        self._url = redis_url
        self._enabled = False

    async def connect(self):
        """连接 Redis（失败时静默降级）"""
        if not self._url:
            logger.info("Redis 未配置，缓存层禁用")
            return
        try:
            import redis.asyncio as aioredis
            self._redis = aioredis.from_url(
                self._url,
                decode_responses=True,
                socket_connect_timeout=3,
            )
            await self._redis.ping()
            self._enabled = True
            logger.info(f"Redis 缓存已连接: {self._url}")
        except Exception as e:
            logger.warning(f"Redis 连接失败，缓存层禁用: {e}")
            self._redis = None
            self._enabled = False

    async def close(self):
        """关闭连接"""
        if self._redis:
            await self._redis.close()
            self._redis = None
            self._enabled = False

    @property
    def enabled(self) -> bool:
        return self._enabled

    async def get(self, key: str) -> Optional[str]:
        """获取缓存值"""
        if not self._enabled:
            return None
        try:
            return await self._redis.get(key)
        except Exception as e:
            logger.warning(f"Redis GET 失败: {e}")
            return None

    async def set(self, key: str, value: str, ttl: int = 3600) -> bool:
        """设置缓存值（默认 TTL 1小时）"""
        if not self._enabled:
            return False
        try:
            await self._redis.setex(key, ttl, value)
            return True
        except Exception as e:
            logger.warning(f"Redis SET 失败: {e}")
            return False

    async def delete(self, key: str) -> bool:
        """删除缓存键"""
        if not self._enabled:
            return False
        try:
            await self._redis.delete(key)
            return True
        except Exception as e:
            logger.warning(f"Redis DELETE 失败: {e}")
            return False

    async def get_json(self, key: str) -> Optional[dict]:
        """获取 JSON 对象"""
        raw = await self.get(key)
        if raw:
            try:
                return json.loads(raw)
            except json.JSONDecodeError:
                return None
        return None

    async def set_json(self, key: str, data: dict, ttl: int = 3600) -> bool:
        """设置 JSON 对象"""
        return await self.set(key, json.dumps(data, ensure_ascii=False), ttl)

    async def flush_pattern(self, pattern: str) -> int:
        """按模式批量删除（如 prediction:*）"""
        if not self._enabled:
            return 0
        try:
            count = 0
            async for key in self._redis.scan_iter(match=pattern):
                await self._redis.delete(key)
                count += 1
            return count
        except Exception as e:
            logger.warning(f"Redis flush_pattern 失败: {e}")
            return 0

    @staticmethod
    def make_key(prefix: str, params: dict) -> str:
        """生成缓存键：prefix + 参数哈希"""
        h = hashlib.md5(json.dumps(params, sort_keys=True).encode()).hexdigest()[:12]
        return f"{prefix}:{h}"


# 全局缓存实例
cache = RedisCache()
