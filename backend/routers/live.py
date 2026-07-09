"""
赛中动态更新 API 路由
支持录入实际比赛结果，运行条件预测
"""
import uuid
import logging
from fastapi import APIRouter, Query, Depends
from typing import Optional
from storage.database import db
from prediction.engine import engine
from middleware import NotFoundError, PredictionError, require_admin, rate_limit
from schemas import (
    LiveResultInput, LiveResultsResponse, StandingsResponse,
    LiveStatusResponse, LivePredictResponse, SuccessResponse, DataResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/live", tags=["赛中动态更新"])

# 模拟端点限流: 每分钟最多 3 次
_sim_limiter = rate_limit(3, 60)


@router.get("/results", summary="获取赛中结果", response_model=LiveResultsResponse)
async def get_live_results(date: Optional[str] = Query(None, description="截止日期，如 2026-06-15")):
    """获取已录入的赛中比赛结果，可选按日期过滤"""
    results = await db.get_live_results(as_of_date=date or "")
    return {"success": True, "count": len(results), "data": results}


@router.post("/result", summary="录入比赛结果", response_model=DataResponse,
             dependencies=[Depends(require_admin)])
async def save_live_result(data: LiveResultInput):
    """
    录入或更新一场比赛的实际结果（需要管理员权限）

    - group_name: 小组名 (A-L)
    - stage: 比赛阶段 (Group/R16/QF/SF/Final)
    - home_team/away_team: 主客队名称
    - home_score/away_score: 常规时间比分
    - home_pen/away_pen: 点球比分（可选）
    """
    result_id = data.id or str(uuid.uuid4())[:8]

    await db.save_live_result(
        result_id=result_id,
        group_name=data.group_name,
        stage=data.stage,
        home_team=data.home_team,
        away_team=data.away_team,
        home_score=data.home_score,
        away_score=data.away_score,
        home_pen=data.home_pen,
        away_pen=data.away_pen,
        match_number=data.match_number,
        played_at=data.played_at,
    )

    # 立即更新引擎的赛中状态
    await engine.load_live_results()

    logger.info(
        f"[赛中更新] 录入结果: {data.home_team} {data.home_score}-{data.away_score} {data.away_team}"
        f" ({data.group_name} {data.stage})"
    )

    return {
        "success": True,
        "data": {
            "id": result_id,
            "message": f"已录入: {data.home_team} {data.home_score}-{data.away_score} {data.away_team}",
        },
    }


@router.delete("/result/{result_id}", summary="删除比赛结果", response_model=SuccessResponse,
               dependencies=[Depends(require_admin)])
async def delete_live_result(result_id: str):
    """删除一条赛中结果（需要管理员权限）"""
    deleted = await db.delete_live_result(result_id)
    if not deleted:
        raise NotFoundError("赛中结果", result_id)

    # 重新加载引擎状态
    await engine.load_live_results()

    logger.info(f"[赛中更新] 删除结果: {result_id}")
    return {"success": True}


@router.get("/standings", summary="小组实时积分榜", response_model=StandingsResponse)
async def get_standings(date: Optional[str] = Query(None, description="截止日期，如 2026-06-15")):
    """获取所有小组的实时积分表，可选按日期过滤"""
    from prediction.constants import GROUPS_2026
    as_of = date or ""

    standings = []
    for group in GROUPS_2026:
        gname = group["name"]
        rankings = await db.get_group_standings(gname, as_of_date=as_of)

        # 如果该组还没有录入结果，显示空积分表
        if not rankings:
            rankings = [
                {"team": t, "played": 0, "w": 0, "d": 0, "l": 0,
                 "gf": 0, "ga": 0, "gd": 0, "points": 0}
                for t in group["teams"]
            ]

        standings.append({"group": gname, "rankings": rankings})

    return {"success": True, "data": standings}


@router.get("/status", summary="赛事进度", response_model=LiveStatusResponse)
async def get_live_status(date: Optional[str] = Query(None, description="截止日期，如 2026-06-15")):
    """获取赛中进度概览，可选按日期过滤"""
    results = await db.get_live_results(as_of_date=date or "")

    group_results = [r for r in results if r.get("stage") == "Group"]
    total_group_matches = 72  # 12组 × 6场
    completed = len(group_results)
    remaining = total_group_matches - completed

    groups_with_results = len(set(r.get("group_name", "") for r in group_results if r.get("group_name")))

    return {
        "success": True,
        "data": {
            "total_group_matches": total_group_matches,
            "completed_matches": completed,
            "remaining_matches": max(0, remaining),
            "groups_with_results": groups_with_results,
            "live_elo_updated": engine.live_elo is not None and len(results) > 0,
        },
    }


@router.post("/predict", summary="赛中条件预测", response_model=LivePredictResponse,
             dependencies=[Depends(_sim_limiter)])
async def run_live_predict(
    n: int = Query(5000, description="模拟次数", ge=100, le=50000),
    date: Optional[str] = Query(None, description="截止日期，如 2026-06-15"),
):
    """
    运行赛中条件预测

    - 已完赛的比赛用实际结果
    - 未打的比赛用蒙特卡洛模拟
    - Elo 评分根据实际比赛结果实时更新
    - 返回更新后的夺冠概率排名
    """
    try:
        result = await engine.run_live_simulation(n_simulations=n, as_of_date=date or "")
    except Exception as e:
        logger.error(f"赛中预测执行失败: {e}")
        raise PredictionError(f"赛中预测执行失败: {str(e)}")
    return {"success": True, "data": result}
