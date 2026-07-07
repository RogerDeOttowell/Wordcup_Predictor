"""
球队相关API路由
"""
from fastapi import APIRouter, Query, Depends
from middleware import NotFoundError, require_admin
from storage.database import db
from collectors import run_collector
from schemas import CountDataResponse, DataResponse

router = APIRouter(prefix="/teams", tags=["球队"])


@router.get("/", summary="获取所有球队", response_model=CountDataResponse)
async def get_all_teams():
    """获取所有参赛球队列表"""
    teams = await db.get_all_teams()
    return {"success": True, "count": len(teams), "data": teams}


@router.get("/{team_name}", summary="获取指定球队详情", response_model=DataResponse)
async def get_team(team_name: str):
    """按名称获取球队详细信息（支持中英文）"""
    team = await db.get_team(team_name)
    if not team:
        raise NotFoundError("球队", team_name)
    return {"success": True, "data": team}


@router.get("/{team_name}/matches", summary="获取球队历史比赛", response_model=CountDataResponse)
async def get_team_matches(team_name: str, year: int = Query(None, description="指定年份")):
    """获取某队的所有/某届比赛记录"""
    matches = await db.get_team_matches(team_name, year)
    return {"success": True, "count": len(matches), "data": matches}


@router.post("/collect", summary="触发球队数据采集", dependencies=[Depends(require_admin)])
async def collect_teams():
    """手动触发球队数据采集任务"""
    result = await run_collector("teams")
    return result
