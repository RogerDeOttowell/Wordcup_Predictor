"""
Elo 评分系统模块
负责: Elo评分构建、衰退机制、Elo→概率转换、配对置信度
"""
import logging
from collections import defaultdict

from prediction.constants import (
    ELO_INITIAL, ELO_DECAY_FACTOR, ELO_STAGE_K, KNOCKOUT_STAGES,
)

logger = logging.getLogger(__name__)


def build_elo_ratings(matches: list[dict], current_year: int = 2026) -> dict[str, float]:
    """
    Elo评分系统：从所有历史比赛计算全局球队评分

    Elo公式:
    - 期望胜率: E_a = 1 / (1 + 10^((R_b - R_a) / 400))
    - 评分更新: R_a_new = R_a + K * G * (S_a - E_a)
    - K值按比赛阶段和年份调整
    - G为净胜球乘数（FIFA方案）:
      - 净胜1球 G=1.0, 净胜2球 G=1.25, 净胜3球 G=1.5, 净胜4+球 G=1.75
      - 淘汰赛 G 打×0.8（节奏保守，1-0不代表弱）
    - 衰退机制: 每届世界杯后，未参赛球队的 Elo 向均值(1500)回归5%
    """
    # 收集所有参赛球队
    all_teams = set()
    for m in matches:
        all_teams.add(m["home_team"])
        all_teams.add(m["away_team"])

    # 初始化评分
    elo = {team: ELO_INITIAL for team in all_teams}

    # 按年份分组处理
    years = sorted(set(m.get("year", 2022) for m in matches))

    for year in years:
        year_matches = [m for m in matches if m.get("year") == year]
        teams_this_year = set()

        for m in year_matches:
            home, away = m["home_team"], m["away_team"]
            hs, as_ = m["home_score"], m["away_score"]
            hp, ap = m.get("home_pen"), m.get("away_pen")
            if hs is None or as_ is None:
                continue

            teams_this_year.add(home)
            teams_this_year.add(away)

            stage = m.get("stage", "Group")

            # K值: 阶段权重 × 年份衰减
            k_base = ELO_STAGE_K.get(stage, 20)
            years_ago = current_year - year
            if years_ago <= 4:
                k_time = 1.0
            elif years_ago <= 8:
                k_time = 0.7
            else:
                k_time = 0.4
            k = k_base * k_time

            # === 净胜球乘数 G ===
            goal_diff = abs(hs - as_)
            if goal_diff == 0:
                g = 1.0
            else:
                g = 1.0 + (goal_diff - 1) * 0.25
                g = min(g, 1.75)
            if stage in KNOCKOUT_STAGES:
                g *= 0.8

            # Elo期望胜率
            r_home = elo[home]
            r_away = elo[away]
            e_home = 1.0 / (1.0 + 10.0 ** ((r_away - r_home) / 400.0))
            e_away = 1.0 - e_home

            # 实际结果
            s_home, s_away = _resolve_result(hs, as_, hp, ap)

            # 更新评分（加入净胜球乘数 G）
            elo[home] = r_home + k * g * (s_home - e_home)
            elo[away] = r_away + k * g * (s_away - e_away)

        # === 衰退机制：未参赛球队 Elo 向均值回归 ===
        for team in all_teams:
            if team not in teams_this_year:
                elo[team] = ELO_INITIAL + (elo[team] - ELO_INITIAL) * ELO_DECAY_FACTOR

    # 输出Top10 Elo评分
    sorted_elo = sorted(elo.items(), key=lambda x: x[1], reverse=True)
    logger.info("[Elo] Top10:")
    for i, (team, rating) in enumerate(sorted_elo[:10], 1):
        logger.info(f"  {i}. {team}: {rating:.0f}")

    return elo


def elo_to_prob(elo_ratings: dict[str, float], team_a: str, team_b: str) -> tuple[float, float, float]:
    """
    从 Elo 评分计算 A胜/B胜/平 概率
    """
    r_a = elo_ratings.get(team_a, ELO_INITIAL)
    r_b = elo_ratings.get(team_b, ELO_INITIAL)

    # Elo 期望胜率
    e_a = 1.0 / (1.0 + 10.0 ** ((r_b - r_a) / 400.0))
    e_b = 1.0 - e_a

    # 从 Elo 差值推算平局概率
    # Elo差值越大，平局概率越低
    elo_diff = abs(r_a - r_b)
    p_draw = max(0.12, 0.32 - elo_diff * 0.002)

    # 归一化
    p_a = e_a * (1.0 - p_draw)
    p_b = e_b * (1.0 - p_draw)

    return p_a, p_b, p_draw


def get_pair_confidence(pair_total_weight: dict[tuple, float], team_a: str, team_b: str) -> float:
    """
    计算配对数据的置信度
    基于历史交锋次数：样本越多越信任配对数据
    返回 0~1，0=无数据，1=大量数据
    """
    pair_key = tuple(sorted([team_a, team_b]))
    total_weight = pair_total_weight.get(pair_key, 0)
    # 置信度函数: weight=1 时 conf≈0.17, weight=5 时 conf≈0.83
    confidence = total_weight / (total_weight + 1.2)
    return min(1.0, confidence)


def _resolve_result(hs: int, as_: int, hp, ap) -> tuple[float, float]:
    """解析比赛结果，返回 (主队得分, 客队得分) 用于 Elo 更新"""
    if hs > as_:
        return 1.0, 0.0
    elif hs < as_:
        return 0.0, 1.0
    else:
        if hp is not None and ap is not None:
            if hp > ap:
                return 1.0, 0.0
            elif ap > hp:
                return 0.0, 1.0
            else:
                return 0.5, 0.5
        return 0.5, 0.5
