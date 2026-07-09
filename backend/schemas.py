"""
Pydantic 请求/响应模型
为所有 API 端点提供类型校验、自动 OpenAPI 文档生成、输入过滤
"""
from pydantic import BaseModel, Field
from typing import Optional


# ─────────────────────── 通用响应 ───────────────────────

class SuccessResponse(BaseModel):
    """通用成功响应"""
    success: bool = True


class DataResponse(BaseModel):
    """带 data 的成功响应"""
    success: bool = True
    data: dict


class CountDataResponse(BaseModel):
    """带 count + data 的成功响应"""
    success: bool = True
    count: int = 0
    data: list


# ─────────────────────── 系统端点 ───────────────────────

class RootResponse(BaseModel):
    name: str
    version: str
    docs: Optional[str] = None
    status: str = "running"


class HealthResponse(BaseModel):
    status: str = Field(..., examples=["healthy", "unhealthy"])


class MetricsResponse(BaseModel):
    uptime_seconds: float
    requests_total: int
    requests_by_status: dict[str, int]
    top_paths: dict[str, int]


# ─────────────────────── 预测端点 ───────────────────────

class TeamProbability(BaseModel):
    """单队预测详情"""
    team: str
    probability: float = Field(..., description="夺冠概率(%)")
    championships: int = Field(..., description="夺冠次数")
    finals: int = Field(0, description="进决赛次数")
    semifinals: int = Field(0, description="进四强次数")


class SimulationData(BaseModel):
    """模拟结果数据"""
    total_simulations: int
    teams_count: int
    top_champion: str
    top_probability: float
    teams: list[TeamProbability]
    algorithm_version: str
    features: list[str]
    cached: bool = False
    cache_version: int = 0


class SimulationResponse(BaseModel):
    success: bool = True
    data: SimulationData


class PredictionStatusData(BaseModel):
    loaded: bool
    teams_in_matrix: int
    pairs_with_history: int
    total_simulations_available: str


class PredictionStatusResponse(BaseModel):
    success: bool = True
    data: PredictionStatusData


class BacktestDetail(BaseModel):
    year: int
    actual_champion: str
    predicted_champion: str
    predicted_probability: Optional[float] = None
    actual_champion_probability: Optional[float] = None
    actual_champion_rank: Optional[int] = None
    hit: bool = False
    top3_hit: bool = False
    top5_hit: bool = False
    past_matches_used: Optional[int] = None
    note: Optional[str] = None


class BacktestData(BaseModel):
    years_tested: int
    hits: int
    hit_rate: float
    top3_hits: int = 0
    top3_hit_rate: float = 0.0
    top5_hits: int = 0
    top5_hit_rate: float = 0.0
    avg_actual_champion_rank: float
    details: list[BacktestDetail]
    note: str = ""


class BacktestResponse(BaseModel):
    success: bool = True
    data: BacktestData


class TopNData(BaseModel):
    total_simulations: int
    ranking: list[TeamProbability]


class TopNResponse(BaseModel):
    success: bool = True
    data: TopNData


# ─────────────────────── 分析端点 ───────────────────────

class TeamWinRate(BaseModel):
    """球队胜率统计"""
    team: str
    played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_for: int = 0
    goals_against: int = 0
    goal_diff: int = 0
    win_rate: float = 0.0
    avg_goals_for: float = 0.0
    avg_goals_against: float = 0.0
    pen_wins: int = 0
    pen_losses: int = 0


class YearFilterResponse(BaseModel):
    success: bool = True
    count: int = 0
    year: Optional[int] = None
    data: list[TeamWinRate]


class RankingResponse(BaseModel):
    success: bool = True
    count: int = 0
    year: Optional[int] = None
    min_matches: int = 3
    data: list[TeamWinRate]


class TeamOverall(BaseModel):
    """球队总体统计"""
    played: int = 0
    wins: int = 0
    draws: int = 0
    losses: int = 0
    goals_for: int = 0
    goals_against: int = 0
    win_rate: float = 0.0


class TeamComparisonData(BaseModel):
    team_a: dict
    team_b: dict
    head_to_head: dict


class TeamComparisonResponse(BaseModel):
    success: bool = True
    data: TeamComparisonData


# ─────────────────────── 采集端点 ───────────────────────

class CollectorStatusResponse(BaseModel):
    success: bool = True
    available_collectors: list[str]
    database_stats: dict


class SchedulerStatusResponse(BaseModel):
    success: bool = True
    data: dict


class SchedulerActionResponse(BaseModel):
    success: bool = True
    message: str = ""
    data: dict


# ─────────────────────── 赛中动态更新端点 ───────────────────

class LiveResultInput(BaseModel):
    """录入赛中比赛结果"""
    id: Optional[str] = None  # 可选，自动生成
    group_name: str = ""
    stage: str = "Group"
    home_team: str
    away_team: str
    home_score: int = 0
    away_score: int = 0
    home_pen: Optional[int] = None
    away_pen: Optional[int] = None
    match_number: Optional[int] = None
    played_at: str = ""


class LiveResult(BaseModel):
    """赛中比赛结果"""
    id: str
    group_name: str = ""
    stage: str = "Group"
    match_number: Optional[int] = None
    home_team: str
    away_team: str
    home_score: int
    away_score: int
    home_pen: Optional[int] = None
    away_pen: Optional[int] = None
    played_at: str = ""


class LiveResultsResponse(BaseModel):
    success: bool = True
    count: int = 0
    data: list[LiveResult]


class GroupStandingTeam(BaseModel):
    team: str
    played: int = 0
    w: int = 0
    d: int = 0
    l: int = 0
    gf: int = 0
    ga: int = 0
    gd: int = 0
    points: int = 0


class GroupStanding(BaseModel):
    group: str
    rankings: list[GroupStandingTeam]


class StandingsResponse(BaseModel):
    success: bool = True
    data: list[GroupStanding]


class LiveStatusData(BaseModel):
    total_group_matches: int = 72
    completed_matches: int = 0
    remaining_matches: int = 72
    groups_with_results: int = 0
    live_elo_updated: bool = False


class LiveStatusResponse(BaseModel):
    success: bool = True
    data: LiveStatusData


class LivePredictResponse(BaseModel):
    success: bool = True
    data: dict
