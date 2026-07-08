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


@router.get(
    "/match-predict/{team_a}/{team_b}",
    summary="单场比分预测",
    dependencies=[Depends(_sim_limiter)],
)
async def match_prediction(
    team_a: str,
    team_b: str,
    n: int = Query(5000, description="模拟次数", ge=100, le=20000),
):
    """预测两队之间的单场比赛结果"""
    if not engine._loaded:
        await engine.load_data()
    try:
        result = engine.predict_match(team_a, team_b, n_simulations=n)
    except Exception as e:
        raise PredictionError(f"比分预测失败: {str(e)}")
    return {"success": True, "data": result}


@router.get("/bracket", summary="赛程对阵图数据")
async def get_bracket():
    """获取 2026 世界杯完整对阵图（小组赛 + 淘汰赛结构）"""
    from storage.database import db
    groups = await db.get_groups_2026()

    knockout_structure = {
        "round_of_32": [
            {"slot": 1, "label": "1A vs 3C/D/E", "team_a": "1A", "team_b": "3C/D/E"},
            {"slot": 2, "label": "1C vs 3A/B/F", "team_a": "1C", "team_b": "3A/B/F"},
            {"slot": 3, "label": "1E vs 3A/B/C", "team_a": "1E", "team_b": "3A/B/C"},
            {"slot": 4, "label": "1G vs 3D/E/F", "team_a": "1G", "team_b": "3D/E/F"},
            {"slot": 5, "label": "1B vs 3E/F/A", "team_a": "1B", "team_b": "3E/F/A"},
            {"slot": 6, "label": "1D vs 3A/B/C", "team_a": "1D", "team_b": "3A/B/C"},
            {"slot": 7, "label": "1F vs 3D/E/B", "team_a": "1F", "team_b": "3D/E/B"},
            {"slot": 8, "label": "1H vs 3F/G/H", "team_a": "1H", "team_b": "3F/G/H"},
            {"slot": 9, "label": "1I vs 3G/H/A", "team_a": "1I", "team_b": "3G/H/A"},
            {"slot": 10, "label": "1K vs 3I/J/L", "team_a": "1K", "team_b": "3I/J/L"},
            {"slot": 11, "label": "1L vs 3I/J/K", "team_a": "1L", "team_b": "3I/J/K"},
            {"slot": 12, "label": "1J vs 3K/L/G", "team_a": "1J", "team_b": "3K/L/G"},
            {"slot": 13, "label": "2A vs 2B", "team_a": "2A", "team_b": "2B"},
            {"slot": 14, "label": "2C vs 2D", "team_a": "2C", "team_b": "2D"},
            {"slot": 15, "label": "2E vs 2F", "team_a": "2E", "team_b": "2F"},
            {"slot": 16, "label": "2G vs 2H", "team_a": "2G", "team_b": "2H"},
        ],
        "round_of_16": [
            {"slot": 17, "label": "W49 vs W50"}, {"slot": 18, "label": "W51 vs W52"},
            {"slot": 19, "label": "W53 vs W54"}, {"slot": 20, "label": "W55 vs W56"},
            {"slot": 21, "label": "W57 vs W58"}, {"slot": 22, "label": "W59 vs W60"},
            {"slot": 23, "label": "W61 vs W62"}, {"slot": 24, "label": "W63 vs W64"},
        ],
        "quarter_finals": [
            {"slot": 25, "label": "W65 vs W66"}, {"slot": 26, "label": "W67 vs W68"},
            {"slot": 27, "label": "W69 vs W70"}, {"slot": 28, "label": "W71 vs W72"},
        ],
        "semi_finals": [
            {"slot": 29, "label": "W73 vs W74"}, {"slot": 30, "label": "W75 vs W76"},
        ],
        "final": {"slot": 31, "label": "W77 vs W78"},
    }

    return {
        "success": True,
        "data": {
            "groups": groups,
            "knockout": knockout_structure,
            "format": "48队12组 → 小组前2 + 8支最佳第3名 → 32强淘汰赛",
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
