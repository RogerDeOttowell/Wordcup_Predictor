"""
数据分析API路由
球队胜率统计、排名、对比分析
"""
from fastapi import APIRouter, Query
from middleware import NotFoundError
from storage.database import db
from schemas import (
    YearFilterResponse, RankingResponse,
    TeamComparisonResponse, DataResponse,
)

router = APIRouter(prefix="/analysis", tags=["数据分析"])


# ========== 固定路径必须在动态路径之前定义 ==========

@router.get("/team-stats", summary="所有球队胜率统计", response_model=YearFilterResponse)
async def team_win_rates(
    year: int = Query(None, description="世界杯年份，不传则统计所有届"),
    min_matches: int = Query(1, description="最少参赛场次过滤", ge=1),
    top: int = Query(None, description="只返回前N名", ge=1),
):
    """
    统计所有球队的比赛胜率

    返回字段:
    - team: 球队名
    - played: 参赛场次
    - wins/draws/losses: 胜/平/负
    - goals_for/goals_against/goal_diff: 进球/失球/净胜球
    - win_rate: 胜率(%)
    - avg_goals_for/avg_goals_against: 场均进球/失球
    - pen_wins/pen_losses: 点球胜/负
    """
    stats = await db.get_team_win_rates(year=year, min_matches=min_matches)
    if top:
        stats = stats[:top]
    return {"success": True, "count": len(stats), "year": year, "data": stats}


@router.get("/team-stats/ranking", summary="胜率排行榜", response_model=RankingResponse)
async def win_rate_ranking(
    year: int = Query(None, description="按年份筛选"),
    min_matches: int = Query(3, description="最少参赛场次", ge=1),
    top: int = Query(20, description="返回前N名", ge=1),
):
    """
    按胜率排名的球队排行榜
    """
    stats = await db.get_team_win_rates(year=year, min_matches=min_matches)
    ranking = stats[:top]

    # 添加排名序号
    for i, team in enumerate(ranking, 1):
        team["rank"] = i

    return {
        "success": True,
        "count": len(ranking),
        "year": year,
        "min_matches": min_matches,
        "data": ranking,
    }


@router.get("/team-stats/comparison", summary="两队对比分析", response_model=TeamComparisonResponse)
async def team_comparison(
    team_a: str = Query(..., description="球队A名称"),
    team_b: str = Query(..., description="球队B名称"),
):
    """
    对比两支球队的胜率、进球、防守等数据，并展示历史交锋记录
    """
    stats_a = await db.get_team_detail_stats(team_a)
    stats_b = await db.get_team_detail_stats(team_b)

    if not stats_a:
        raise NotFoundError("球队", team_a, details={"reason": "无比赛数据"})
    if not stats_b:
        raise NotFoundError("球队", team_b, details={"reason": "无比赛数据"})

    # 历史交锋统计（DB 层 SQL 聚合）
    head_to_head = await db.get_head_to_head(team_a, team_b)

    return {
        "success": True,
        "data": {
            "team_a": {"name": team_a, "overall": stats_a["overall"]},
            "team_b": {"name": team_b, "overall": stats_b["overall"]},
            "head_to_head": head_to_head,
        },
    }


# ========== 动态路径放在最后 ==========

@router.get("/team-stats/{team_name}", summary="单队详细统计", response_model=DataResponse)
async def team_detail_stats(team_name: str):
    """
    获取单个球队的详细统计分析

    返回:
    - overall: 总体胜率统计
    - yearly: 各届世界杯分项统计
    - by_stage: 按比赛阶段（小组赛/淘汰赛/决赛等）统计
    """
    stats = await db.get_team_detail_stats(team_name)
    if not stats:
        raise NotFoundError("球队", team_name, details={"reason": "无比赛数据"})
    return {"success": True, "data": stats}
