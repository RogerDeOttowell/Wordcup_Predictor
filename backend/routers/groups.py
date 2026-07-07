"""
2026世界杯分组API路由
"""
from fastapi import APIRouter
from storage.database import db
from collectors import run_collector

router = APIRouter(prefix="/groups", tags=["分组"])


@router.get("/", summary="获取2026世界杯所有小组")
async def get_all_groups():
    """获取12个小组的分组信息与对阵表"""
    groups = await db.get_groups_2026()
    return {"success": True, "count": len(groups), "data": groups}


@router.post("/collect", summary="触发分组数据采集")
async def collect_groups():
    """手动触发2026世界杯分组数据采集"""
    result = await run_collector("groups_2026")
    return result
