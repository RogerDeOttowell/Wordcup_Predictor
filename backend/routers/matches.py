"""
比赛相关API路由
"""
from fastapi import APIRouter, Query, HTTPException
from storage.database import db
from collectors import run_collector
from schemas import CountDataResponse

router = APIRouter(prefix="/matches", tags=["比赛"])


@router.get("/", summary="获取比赛记录", response_model=CountDataResponse)
async def get_matches(year: int = Query(None, description="世界杯年份")):
    """获取历史比赛记录，可按年份筛选"""
    if year:
        matches = await db.get_matches_by_year(year)
    else:
        # 默认返回近几届
        matches = await db.get_matches_by_year(2022)
    return {"success": True, "count": len(matches), "data": matches}


@router.get("/editions", summary="获取所有世界杯届次", response_model=CountDataResponse)
async def get_editions():
    """获取历届世界杯冠军/亚军/举办地等信息"""
    editions = await db.get_editions()
    return {"success": True, "count": len(editions), "data": editions}


@router.post("/collect", summary="触发比赛数据采集")
async def collect_matches():
    """手动触发历史比赛数据采集"""
    result = await run_collector("matches")
    return result
