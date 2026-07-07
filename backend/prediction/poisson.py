"""
泊松进球模型与单场模拟模块
负责: 泊松分布采样、单场比赛模拟（含点球大战）
"""
import random
import math
import logging

from prediction.constants import (
    POISSON_BASE_LAM, POISSON_HOST_LAM, POISSON_ELO_ADJ_CAP,
    ELO_INITIAL, HOSTS_2026,
)

logger = logging.getLogger(__name__)


def poisson_sample(lam: float) -> int:
    """泊松分布采样 (Knuth算法)"""
    lam = max(0.1, lam)
    L = math.exp(-lam)
    k = 0
    p = 1.0
    while p > L:
        k += 1
        p *= random.random()
    return k - 1


def simulate_single_match(
    team_a: str,
    team_b: str,
    elo_ratings: dict[str, float],
    form_factor: dict[str, float],
    penalty_record: dict[str, dict],
    allow_draw: bool = True,
) -> tuple[int, int, str | None]:
    """
    模拟单场比赛
    泊松进球模型，λ基于Elo差值动态计算

    λ_a = BASE_LAM * (1 + elo_adj) * form_a * host_a
    λ_b = BASE_LAM * (1 - elo_adj) * form_b * host_b

    小组赛: 直接Poisson采样，允许平局
    淘汰赛: Poisson采样，平局时点球大战
    """
    # Elo差值
    elo_a = elo_ratings.get(team_a, ELO_INITIAL)
    elo_b = elo_ratings.get(team_b, ELO_INITIAL)
    elo_diff = (elo_a - elo_b) / 400.0  # 归一化

    # 动态状态因子
    form_a = form_factor.get(team_a, 1.0)
    form_b = form_factor.get(team_b, 1.0)

    # 东道主优势（用于Poisson进球模型，温和版）
    host_a = POISSON_HOST_LAM if team_a in HOSTS_2026 else 1.0
    host_b = POISSON_HOST_LAM if team_b in HOSTS_2026 else 1.0

    # λ计算：Elo差值映射为攻防优势，封顶防止极端比分
    elo_adj = max(-POISSON_ELO_ADJ_CAP, min(POISSON_ELO_ADJ_CAP, elo_diff * 0.12))
    lam_a = POISSON_BASE_LAM * (1.0 + elo_adj) * form_a * host_a
    lam_b = POISSON_BASE_LAM * (1.0 - elo_adj) * form_b * host_b

    # Poisson采样
    goals_a = poisson_sample(lam_a)
    goals_b = poisson_sample(lam_b)

    if goals_a > goals_b:
        return goals_a, goals_b, team_a
    elif goals_b > goals_a:
        return goals_a, goals_b, team_b
    else:
        # 平局
        if not allow_draw:
            # === 淘汰赛：点球大战 ===
            winner = simulate_penalty_shootout(
                team_a, team_b, elo_ratings, form_factor, penalty_record
            )
            return goals_a, goals_b, winner
        return goals_a, goals_b, None  # 小组赛平局


def simulate_penalty_shootout(
    team_a: str,
    team_b: str,
    elo_ratings: dict[str, float],
    form_factor: dict[str, float],
    penalty_record: dict[str, dict],
) -> str:
    """
    模拟点球大战
    综合三个维度，每个维度产生一个A胜概率，加权平均:
    1. Elo实力 (权重60%) — 强队整体更稳定
    2. 动态状态 (权重20%) — 当前届表现好的队更自信
    3. 点球历史 (权重20%) — 有点球胜绩的队更有经验
    """
    elo_a = elo_ratings.get(team_a, ELO_INITIAL)
    elo_b = elo_ratings.get(team_b, ELO_INITIAL)
    form_a = form_factor.get(team_a, 1.0)
    form_b = form_factor.get(team_b, 1.0)

    # Elo 分量: 用 Elo 公式算期望胜率
    p_elo_a = 1.0 / (1.0 + 10.0 ** ((elo_b - elo_a) / 400.0))

    # 状态分量: 状态好的队点球更自信
    p_form_a = form_a / (form_a + form_b)

    # 点球历史分量: 胜+2.0, 负-0.5, 基础1.0
    pen_a = penalty_record.get(team_a, {"w": 0, "l": 0})
    pen_b = penalty_record.get(team_b, {"w": 0, "l": 0})
    score_a = max(0.1, pen_a["w"] * 2.0 - pen_a["l"] * 0.5 + 1.0)
    score_b = max(0.1, pen_b["w"] * 2.0 - pen_b["l"] * 0.5 + 1.0)
    p_pen_a = score_a / (score_a + score_b)

    # 加权平均三个概率
    w_elo, w_form, w_pen = 0.60, 0.20, 0.20
    prob_a = w_elo * p_elo_a + w_form * p_form_a + w_pen * p_pen_a

    return team_a if random.random() < prob_a else team_b
