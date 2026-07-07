"""
球员相关API路由
"""
from fastapi import APIRouter, Query
from storage.database import db
from collectors import run_collector

router = APIRouter(prefix="/players", tags=["球员"])


@router.get("/", summary="获取球员列表")
async def get_players(team: str = Query(..., description="国家队名称（英文）")):
    """获取指定国家队的所有球员"""
    players = await db.get_players_by_team(team)
    return {"success": True, "team": team, "count": len(players), "data": players}


@router.post("/collect", summary="触发球员数据采集")
async def collect_players():
    """手动触发球员数据采集"""
    result = await run_collector("players")
    return result
