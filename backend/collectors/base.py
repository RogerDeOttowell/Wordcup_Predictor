"""
世界杯预测Agent - 数据采集器基类
"""
import asyncio
import httpx
import logging
import random
from abc import ABC, abstractmethod
from storage.database import db

logger = logging.getLogger(__name__)

# 重试配置
_MAX_RETRIES = 3          # 最大重试次数
_BASE_DELAY = 1.0         # 初始等待秒数
_BACKOFF_FACTOR = 2.0     # 退避倍数
_RETRYABLE_STATUS = {500, 502, 503, 504}  # 可重试的 HTTP 状态码


class BaseCollector(ABC):
    """数据采集器基类"""

    name: str = "base"
    description: str = ""

    def __init__(self):
        self.client = httpx.AsyncClient(
            timeout=30.0,
            headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                              "(KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
                "Accept-Language": "en-US,en;q=0.9,zh-CN;q=0.8",
            },
            follow_redirects=True,
        )
        self.collected_count = 0

    async def run(self) -> dict:
        """执行采集任务（统一入口）"""
        logger.info(f"[{self.name}] 开始采集: {self.description}")
        await db.log_collection(self.name, "running")
        try:
            result = await self.collect()
            await db.log_collection(self.name, "success", self.collected_count, f"成功采集 {self.collected_count} 条")
            logger.info(f"[{self.name}] 采集完成，共 {self.collected_count} 条")
            return {"success": True, "collector": self.name, "count": self.collected_count, "data": result}
        except Exception as e:
            # 对外脱敏：只暴露异常类型，不暴露 URL/路径等内部信息
            safe_msg = f"采集失败: {type(e).__name__}"
            logger.error(f"[{self.name}] 采集失败: {e}")
            await db.log_collection(self.name, "failed", 0, safe_msg)
            return {"success": False, "collector": self.name, "error": safe_msg}

    @abstractmethod
    async def collect(self) -> list | dict:
        """子类实现具体采集逻辑"""
        ...

    async def _get_with_retry(self, url: str, params: dict = None) -> httpx.Response:
        """带指数退避重试的 GET 请求"""
        last_exc = None
        for attempt in range(_MAX_RETRIES + 1):
            try:
                resp = await self.client.get(url, params=params)
                if resp.status_code in _RETRYABLE_STATUS and attempt < _MAX_RETRIES:
                    logger.warning(
                        f"[{self.name}] {url} 返回 {resp.status_code}，"
                        f"第{attempt+1}次重试..."
                    )
                    delay = _BASE_DELAY * (_BACKOFF_FACTOR ** attempt) + random.uniform(0, 0.5)
                    await asyncio.sleep(delay)
                    continue
                resp.raise_for_status()
                return resp
            except httpx.TransportError as e:
                last_exc = e
                if attempt < _MAX_RETRIES:
                    delay = _BASE_DELAY * (_BACKOFF_FACTOR ** attempt) + random.uniform(0, 0.5)
                    logger.warning(
                        f"[{self.name}] 网络异常({type(e).__name__})，"
                        f"{delay:.1f}s 后第{attempt+1}次重试: {url}"
                    )
                    await asyncio.sleep(delay)
                else:
                    raise
        raise last_exc  # 理论上不会到这里

    async def fetch_json(self, url: str, params: dict = None) -> dict | list:
        """GET请求并返回JSON（带自动重试）"""
        resp = await self._get_with_retry(url, params)
        return resp.json()

    async def fetch_html(self, url: str) -> str:
        """GET请求并返回HTML文本（带自动重试）"""
        resp = await self._get_with_retry(url)
        return resp.text

    async def close(self):
        """关闭HTTP客户端"""
        await self.client.aclose()
