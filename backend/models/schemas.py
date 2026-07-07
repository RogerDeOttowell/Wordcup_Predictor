"""
世界杯预测Agent - 数据模型定义
"""
from pydantic import BaseModel, Field
from typing import Optional


# ==================== 球队模型 ====================

class Team(BaseModel):
    """球队信息"""
    id: Optional[str] = None
    name: str = Field(..., description="球队名称（英文）")
    name_cn: str = Field("", description="球队名称（中文）")
    fifa_code: str = Field("", description="FIFA三字母代码")
    confederation: str = Field("", description="所属联合会: AFC/CAF/CONCACAF/CONMEBOL/OFC/UEFA")
    fifa_ranking: Optional[int] = Field(None, description="FIFA世界排名")
    elo_rating: Optional[float] = Field(None, description="Elo评分")
    group: Optional[str] = Field(None, description="2026世界杯小组（A-L）")
    coach: str = Field("", description="主教练")
    founded: Optional[int] = Field(None, description="足协成立年份")


class TeamDetail(Team):
    """球队详情（含统计数据）"""
    world_cup_appearances: int = Field(0, description="世界杯参赛次数")
    world_cup_titles: int = Field(0, description="世界杯冠军次数")
    best_result: str = Field("", description="世界杯最佳成绩")
    last_appearance: Optional[int] = Field(None, description="最近一次参赛年份")


# ==================== 球员模型 ====================

class Player(BaseModel):
    """球员信息"""
    id: Optional[str] = None
    name: str = Field(..., description="球员姓名")
    name_cn: str = Field("", description="中文姓名")
    team: str = Field(..., description="所属国家队")
    position: str = Field("", description="位置: GK/DF/MF/FW")
    club: str = Field("", description="当前俱乐部")
    age: Optional[int] = None
    caps: int = Field(0, description="国家队出场次数")
    goals: int = Field(0, description="国家队进球数")
    market_value: Optional[str] = Field(None, description="市场估值")


# ==================== 历史比赛模型 ====================

class HistoricalMatch(BaseModel):
    """历史比赛记录"""
    id: Optional[str] = None
    year: int = Field(..., description="世界杯年份")
    stage: str = Field(..., description="比赛阶段: Group/R16/QF/SF/Final/3rdPlace")
    date: str = Field("", description="比赛日期")
    home_team: str = Field(..., description="主队名称")
    away_team: str = Field(..., description="客队名称")
    home_score: Optional[int] = Field(None, description="主队得分")
    away_score: Optional[int] = Field(None, description="客队得分")
    home_pen: Optional[int] = Field(None, description="主队点球数")
    away_pen: Optional[int] = Field(None, description="客队点球数")
    venue: str = Field("", description="比赛场馆")
    city: str = Field("", description="城市")
    attendance: Optional[int] = Field(None, description="到场观众数")


# ==================== 小组模型 ====================

class GroupStanding(BaseModel):
    """小组排名"""
    group: str = Field(..., description="小组名: A-L")
    team: str = Field(..., description="球队名称")
    played: int = Field(0, description="已赛场次")
    won: int = Field(0, description="胜场")
    drawn: int = Field(0, description="平场")
    lost: int = Field(0, description="负场")
    goals_for: int = Field(0, description="进球数")
    goals_against: int = Field(0, description="失球数")
    goal_difference: int = Field(0, description="净胜球")
    points: int = Field(0, description="积分")


class Group2026(BaseModel):
    """2026世界杯小组"""
    group: str = Field(..., description="小组名: A-L")
    teams: list[str] = Field(default_factory=list, description="小组内球队列表")


# ==================== 世界杯届次模型 ====================

class WorldCupEdition(BaseModel):
    """世界杯届次信息"""
    year: int = Field(..., description="世界杯年份")
    host: str = Field("", description="举办国")
    champion: str = Field("", description="冠军")
    runner_up: str = Field("", description="亚军")
    third: str = Field("", description="季军")
    fourth: str = Field("", description="第四名")
    goals_scored: int = Field(0, description="总进球数")
    matches_played: int = Field(0, description="总比赛场次")
    top_scorer: str = Field("", description="最佳射手")
    top_scorer_goals: int = Field(0, description="最佳射手进球数")


# ==================== 2026世界杯赛程模型 ====================

class MatchSchedule(BaseModel):
    """赛程对阵"""
    match_id: Optional[str] = None
    stage: str = Field(..., description="阶段: group/r16/qf/sf/final")
    match_number: Optional[int] = None
    team_a: str = Field("", description="球队A")
    team_b: str = Field("", description="球队B")
    date: str = Field("", description="比赛日期")
    venue: str = Field("", description="场馆")
    city: str = Field("", description="城市")
    group: Optional[str] = Field(None, description="所属小组（小组赛阶段）")


# ==================== API响应模型 ====================

class APIResponse(BaseModel):
    """统一API响应"""
    success: bool = True
    message: str = "ok"
    data: Optional[dict | list] = None
