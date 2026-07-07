"""
冠军预测API路由
蒙特卡洛模拟预测接口
"""
import logging
from fastapi import APIRouter, Query, Depends
from typing import Optional
from prediction.engine import engine
from middleware import NotFoundError, PredictionError, require_admin, rate_limit
from schemas import (
    SimulationResponse, PredictionStatusResponse, DataResponse,
    TopNResponse, BacktestResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/prediction", tags=["冠军预测"])

# 模拟类端点共享限流器: 每分钟最多 5 次（防止 CPU 耗尽）
_sim_limiter = rate_limit(5, 60)


@router.post("/simulate", summary="运行蒙特卡洛模拟", response_model=SimulationResponse, dependencies=[Depends(_sim_limiter)])
async def run_simulation(
    n: int = Query(10000, description="模拟次数", ge=100, le=100000),
):
    """
    运行蒙特卡洛模拟预测各队夺冠概率

    模拟流程:
    1. 小组赛: 48队12组循环赛
    2. 晋级: 前2名(24队) + 8支最佳第3名 = 32强
    3. 淘汰赛: R32 → R16 → QF → SF → Final

    返回各队夺冠概率排名
    """
    try:
        result = await engine.run_simulation(n_simulations=n)
    except Exception as e:
        logger.error(f"模拟执行失败: {e}")
        raise PredictionError(f"模拟执行失败: {str(e)}")
    return {"success": True, "data": result}


@router.get("/status", summary="预测引擎状态", response_model=PredictionStatusResponse)
async def prediction_status():
    """查看预测引擎数据加载状态和胜率矩阵信息"""
    if not engine._loaded:
        await engine.load_data()

    # 获取矩阵中覆盖的球队数
    teams_in_matrix = len(engine.team_strength)
    pairs_with_data = sum(
        1 for team in engine.win_matrix
        for _ in engine.win_matrix[team]
    ) // 2  # 除以2因为对称

    return {
        "success": True,
        "data": {
            "loaded": engine._loaded,
            "teams_in_matrix": teams_in_matrix,
            "pairs_with_history": pairs_with_data,
            "total_simulations_available": "100 ~ 100000",
        },
    }


@router.get("/probability/{team_name}", summary="查询单队夺冠概率", response_model=DataResponse, dependencies=[Depends(_sim_limiter)])
async def team_championship_probability(
    team_name: str,
    n: int = Query(5000, description="模拟次数", ge=100, le=50000),
):
    """
    运行模拟并返回指定球队的夺冠概率详情

    包含: 夺冠概率、进决赛概率、进四强概率
    """
    result = await engine.run_simulation(n_simulations=n)

    # 查找目标球队
    target = None
    for t in result["teams"]:
        if t["team"].lower() == team_name.lower():
            target = t
            break

    if not target:
        raise NotFoundError(
            "球队",
            team_name,
            details={"reason": "未找到该球队，可能不在 2026 参赛名单中"},
        )

    return {"success": True, "data": target}


@router.get("/top/{n_teams}", summary="夺冠概率 Top N", response_model=TopNResponse, dependencies=[Depends(_sim_limiter)])
async def top_n_champions(
    n_teams: int = 10,
    n_simulations: int = Query(10000, description="模拟次数", ge=100, le=100000),
):
    """
    获取夺冠概率最高的前N支球队
    """
    result = await engine.run_simulation(n_simulations=n_simulations)
    top = result["teams"][:n_teams]

    # 添加排名
    for i, t in enumerate(top, 1):
        t["rank"] = i

    return {
        "success": True,
        "data": {
            "total_simulations": result["total_simulations"],
            "ranking": top,
        },
    }


@router.post(
    "/backtest", summary="回测验证", response_model=BacktestResponse,
    dependencies=[Depends(require_admin), Depends(rate_limit(3, 60))],
)
async def run_backtest(
    years: Optional[str] = Query(None, description="验证年份，逗号分隔，如 '2022,2018,2014'"),
    n_simulations: int = Query(2000, description="每届模拟次数", ge=100, le=10000),
):
    """
    回测验证: 用历史世界杯数据验证预测算法准确度

    对每届世界杯:
    1. 仅使用该年之前的历史数据建模
    2. 模拟N次，预测冠军
    3. 对比实际冠军，判断是否命中

    返回命中率、实际冠军平均排名等指标
    """
    year_list = None
    if years:
        try:
            year_list = [int(y.strip()) for y in years.split(",")]
        except ValueError:
            from middleware import ValidationError
            raise ValidationError("年份格式错误，应为数字逗号分隔，如 '2022,2018'")

    try:
        result = await engine.backtest(years=year_list, n_simulations=n_simulations)
    except Exception as e:
        logger.error(f"回测执行失败: {e}")
        raise PredictionError(f"回测执行失败: {str(e)}")
    return {"success": True, "data": result}
