"""
淘汰赛模拟模块
负责: 单轮淘汰赛、完整锦标赛模拟
"""
import logging

from prediction.constants import R32_BRACKET_KEYS
from prediction.poisson import simulate_single_match
from prediction.group_stage import simulate_group_stage, select_advancing_teams

logger = logging.getLogger(__name__)


def simulate_knockout_round(
    teams: list[str],
    elo_ratings: dict[str, float],
    form_factor: dict[str, float],
    penalty_record: dict[str, dict],
) -> list[str]:
    """
    模拟一轮淘汰赛（顺序配对: 0v1, 2v3, ...）
    输入: 球队名称列表（偶数个）
    返回: 胜者列表（一半数量）
    """
    winners = []
    for i in range(0, len(teams) - 1, 2):
        team_a = teams[i]
        team_b = teams[i + 1]
        _, _, winner = simulate_single_match(
            team_a, team_b, elo_ratings, form_factor, penalty_record,
            allow_draw=False,
        )
        winners.append(winner)
    return winners


def simulate_full_tournament(
    elo_ratings: dict[str, float],
    form_factor: dict[str, float],
    penalty_record: dict[str, dict],
) -> tuple[str, list[str], list[str]]:
    """
    模拟一届完整世界杯
    返回: (冠军, 决赛队[2], 四强队[4])
    """
    # 1. 小组赛
    group_results = simulate_group_stage(elo_ratings, form_factor, penalty_record)

    # 2. 选出32强
    advancing = select_advancing_teams(group_results)

    # 3. 按签表排列32队
    r32_teams = []
    for key in R32_BRACKET_KEYS:
        team = advancing.get(key, None)
        if team:
            r32_teams.append(team)

    # 如果不足32队，用已晋级的球队填充
    while len(r32_teams) < 32:
        for key in sorted(advancing.keys()):
            if advancing[key] not in r32_teams:
                r32_teams.append(advancing[key])
                if len(r32_teams) >= 32:
                    break

    # 4. 淘汰赛: R32 → R16 → QF → SF → Final
    r16_teams = simulate_knockout_round(r32_teams, elo_ratings, form_factor, penalty_record)
    qf_teams = simulate_knockout_round(r16_teams, elo_ratings, form_factor, penalty_record)
    sf_teams = simulate_knockout_round(qf_teams, elo_ratings, form_factor, penalty_record)
    finalists = simulate_knockout_round(sf_teams, elo_ratings, form_factor, penalty_record)
    champion = simulate_knockout_round(finalists, elo_ratings, form_factor, penalty_record)

    return champion[0] if champion else "Unknown", finalists, sf_teams
