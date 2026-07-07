"""
世界杯预测Agent - 数据定时刷新调度器
在世界杯进行期间自动拉取最新比赛结果，实现增量更新
"""
import asyncio
import logging
import time
from datetime import datetime
from storage.database import db
from collectors import run_collector
from prediction.engine import engine

logger = logging.getLogger(__name__)


class DataRefreshScheduler:
    """数据定时刷新调度器"""

    def __init__(self):
        self._task: asyncio.Task | None = None
        self._running = False
        self.interval_seconds: int = 300  # 默认5分钟
        self.last_refresh: datetime | None = None
        self.last_result: dict | None = None
        self.refresh_count: int = 0
        self.total_new_matches: int = 0
        self.enabled: bool = False
        self._lock = asyncio.Lock()

    @property
    def is_running(self) -> bool:
        return self._running and self._task is not None and not self._task.done()

    def start(self, interval: int | None = None):
        """启动定时刷新"""
        if interval is not None:
            self.interval_seconds = interval
        if self.is_running:
            logger.warning("调度器已在运行中，跳过重复启动")
            return
        self.enabled = True
        self._running = True
        self._task = asyncio.create_task(self._refresh_loop())
        logger.info(f"数据刷新调度器已启动，间隔 {self.interval_seconds}s")

    def stop(self):
        """停止定时刷新"""
        self.enabled = False
        self._running = False
        if self._task and not self._task.done():
            self._task.cancel()
            self._task = None
        logger.info("数据刷新调度器已停止")

    async def _refresh_loop(self):
        """定时刷新主循环 — 单次刷新失败不影响循环，自动继续"""
        logger.info(f"刷新循环启动，间隔={self.interval_seconds}s")
        consecutive_failures = 0
        max_consecutive_failures = 10  # 连续失败10次后停止，防止无限错误循环
        try:
            while self._running:
                await asyncio.sleep(self.interval_seconds)
                if not self._running:
                    break
                try:
                    await self._do_refresh()
                    consecutive_failures = 0  # 成功则重置计数
                except Exception as e:
                    consecutive_failures += 1
                    logger.error(
                        f"刷新任务异常(连续第{consecutive_failures}次): {e}"
                    )
                    if consecutive_failures >= max_consecutive_failures:
                        logger.error(
                            f"连续失败 {max_consecutive_failures} 次，停止调度器"
                        )
                        break
        except asyncio.CancelledError:
            logger.info("刷新循环被取消")
        finally:
            self._running = False

    async def _do_refresh(self):
        """执行一次增量刷新"""
        async with self._lock:
            start = time.time()
            logger.info("=" * 50)
            logger.info(f"[调度器] 第 {self.refresh_count + 1} 次增量刷新开始")

            # 记录刷新前数据量
            stats_before = await db.get_statistics()
            matches_before = stats_before.get("historical_matches", 0)

            refresh_details = {}
            new_matches_total = 0

            # 1. 刷新比赛数据（最关键，增量更新）
            try:
                result = await run_collector("matches")
                if result.get("success"):
                    stats_after_matches = await db.get_statistics()
                    new_matches = stats_after_matches["historical_matches"] - matches_before
                    new_matches_total = new_matches
                    refresh_details["matches"] = {
                        "status": "success",
                        "total": stats_after_matches["historical_matches"],
                        "new": new_matches,
                    }
                    if new_matches > 0:
                        logger.info(f"[调度器] 发现 {new_matches} 场新比赛！")
                    else:
                        logger.info("[调度器] 比赛数据无变化")
                else:
                    refresh_details["matches"] = {
                        "status": "failed",
                        "error": result.get("error", ""),
                    }
                    logger.warning(f"[调度器] 比赛刷新失败: {result.get('error')}")
            except Exception as e:
                refresh_details["matches"] = {"status": "error", "error": str(e)}
                logger.error(f"[调度器] 比赛刷新异常: {e}")

            # 2. 刷新球队数据（FIFA排名可能更新）
            try:
                result = await run_collector("teams")
                refresh_details["teams"] = {
                    "status": "success" if result.get("success") else "failed",
                    "count": result.get("count", 0),
                }
            except Exception as e:
                refresh_details["teams"] = {"status": "error", "error": str(e)}

            # 数据变更后清除预测缓存
            if new_matches_total > 0:
                engine.invalidate_cache()
                engine._loaded = False  # 强制重新加载数据
                logger.info("[调度器] 发现新比赛，已清除预测缓存")

            elapsed = round(time.time() - start, 2)
            self.refresh_count += 1
            self.total_new_matches += new_matches_total
            self.last_refresh = datetime.now()
            self.last_result = {
                "refresh_number": self.refresh_count,
                "timestamp": self.last_refresh.isoformat(),
                "elapsed_seconds": elapsed,
                "new_matches_found": new_matches_total,
                "details": refresh_details,
                "stats_after": await db.get_statistics(),
            }

            logger.info(
                f"[调度器] 刷新完成 #{self.refresh_count} "
                f"耗时={elapsed}s 新比赛={new_matches_total}"
            )
            logger.info("=" * 50)

    async def refresh_now(self) -> dict:
        """手动触发一次即时刷新（不受定时间隔限制）"""
        if self._lock.locked():
            return {"success": False, "message": "刷新任务正在执行中，请稍后再试"}
        await self._do_refresh()
        return self.last_result or {"success": True, "message": "刷新完成"}

    def get_status(self) -> dict:
        """获取调度器当前状态"""
        return {
            "enabled": self.enabled,
            "is_running": self.is_running,
            "interval_seconds": self.interval_seconds,
            "refresh_count": self.refresh_count,
            "total_new_matches_found": self.total_new_matches,
            "last_refresh": self.last_refresh.isoformat() if self.last_refresh else None,
            "last_result": self.last_result,
        }


# 全局调度器实例
scheduler = DataRefreshScheduler()
