"""
数据采集控制API路由
"""
import logging
from fastapi import APIRouter, Query, Depends
from collectors import run_collector, run_all_collectors, ALL_COLLECTORS
from storage.database import db
from scheduler import scheduler
from middleware import CollectorError, ValidationError, require_admin
from schemas import CollectorStatusResponse, SchedulerStatusResponse, SchedulerActionResponse, DataResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/collector", tags=["数据采集"])


@router.get("/status", summary="采集器状态", response_model=CollectorStatusResponse)
async def collector_status():
    """列出所有可用采集器及数据库统计"""
    stats = await db.get_statistics()
    return {
        "success": True,
        "available_collectors": list(ALL_COLLECTORS.keys()),
        "database_stats": stats,
    }


@router.post("/run/{name}", summary="运行指定采集器", dependencies=[Depends(require_admin)])
async def run_named_collector(name: str):
    """运行指定采集器: teams/matches/players/groups_2026/extra_matches"""
    if name not in ALL_COLLECTORS:
        raise ValidationError(
            f"未知采集器 '{name}'，可用: {list(ALL_COLLECTORS.keys())}"
        )
    result = await run_collector(name)
    if not result.get("success"):
        logger.warning(f"采集器 {name} 失败: {result.get('error')}")
        # 返回成功=False + 错误详情，不抛异常（采集失败不是 API 错误）
    return result


@router.post("/run-all", summary="运行所有采集器", dependencies=[Depends(require_admin)])
async def run_all():
    """按顺序运行全部采集器"""
    results = await run_all_collectors()
    return {
        "success": True,
        "results": results,
        "summary": {
            r["collector"]: {"success": r["success"], "count": r.get("count", 0)}
            for r in results
        }
    }


# ==================== 定时刷新调度器 API ====================

@router.get("/scheduler/status", summary="调度器状态", response_model=SchedulerStatusResponse)
async def scheduler_status():
    """查看定时刷新调度器的当前状态、刷新历史"""
    return {"success": True, "data": scheduler.get_status()}


@router.post("/scheduler/start", summary="启动定时刷新", response_model=SchedulerActionResponse, dependencies=[Depends(require_admin)])
async def scheduler_start(
    interval: int = Query(300, description="刷新间隔(秒)", ge=30, le=86400),
):
    """启动定时数据刷新调度器，自动拉取最新比赛数据"""
    if scheduler.is_running:
        raise ValidationError(f"调度器已在运行中，当前间隔 {scheduler.interval_seconds}s")
    scheduler.start(interval=interval)
    return {
        "success": True,
        "message": f"调度器已启动，每 {interval}s 自动刷新数据",
        "data": scheduler.get_status(),
    }


@router.post("/scheduler/stop", summary="停止定时刷新", response_model=SchedulerActionResponse, dependencies=[Depends(require_admin)])
async def scheduler_stop():
    """停止定时数据刷新"""
    if not scheduler.is_running:
        raise ValidationError("调度器未运行")
    scheduler.stop()
    return {
        "success": True,
        "message": "调度器已停止",
        "data": scheduler.get_status(),
    }


@router.post("/scheduler/refresh-now", summary="立即刷新一次", response_model=DataResponse, dependencies=[Depends(require_admin)])
async def scheduler_refresh_now():
    """立即执行一次数据刷新（不等定时周期）"""
    result = await scheduler.refresh_now()
    return {"success": True, "data": result}
