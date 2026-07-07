"""
小组赛模拟模块
负责: 小组赛循环赛模拟、晋级队伍选拔
"""
import logging

from prediction.constants import GROUPS_2026, GROUP_MATCH_PAIRS
from prediction.poisson import simulate_single_match

logger = logging.getLogger(__name__)


def simulate_group_stage(
    elo_ratings: dict[str, float],
    form_factor: dict[str, float],
    penalty_record: dict[str, dict],
) -> list[dict]:
    """
    模拟小组赛
    返回: [{"group": "A", "rankings": [("Argentina", 9, 3, 0, 0, ...), ...]}, ...]
    """
    group_results = []

    for group in GROUPS_2026:
        teams = group["teams"]
        # 积分表: {team: [积分, 胜, 平, 负, 进球, 失球, 净胜球]}
        table = {t: [0, 0, 0, 0, 0, 0, 0] for t in teams}

        # 模拟6场小组赛
        for i, j in GROUP_MATCH_PAIRS:
            if i >= len(teams) or j >= len(teams):
                continue
            team_a, team_b = teams[i], teams[j]
            result = simulate_single_match(
                team_a, team_b, elo_ratings, form_factor, penalty_record,
                allow_draw=True,
            )
            # result: (goals_a, goals_b, winner_or_None)
            ga, gb, _ = result

            table[team_a][4] += ga  # 进球
            table[team_a][5] += gb  # 失球
            table[team_a][6] += ga - gb  # 净胜球
            table[team_b][4] += gb
            table[team_b][5] += ga
            table[team_b][6] += gb - ga

            if ga > gb:
                table[team_a][0] += 3  # 胜+3分
                table[team_a][1] += 1
                table[team_b][3] += 1
            elif ga < gb:
                table[team_b][0] += 3
                table[team_b][1] += 1
                table[team_a][3] += 1
            else:
                table[team_a][0] += 1  # 平+1分
                table[team_a][2] += 1
                table[team_b][0] += 1
                table[team_b][2] += 1

        # 排序: 积分 → 净胜球 → 进球
        rankings = sorted(
            [(team, *stats) for team, stats in table.items()],
            key=lambda x: (x[1], x[7], x[4]),  # 积分, 净胜球, 进球
            reverse=True
        )
        group_results.append({
            "group": group["name"],
            "rankings": rankings,  # [(team, pts, w, d, l, gf, ga, gd), ...]
        })

    return group_results


def select_advancing_teams(group_results: list[dict]) -> dict[str, str]:
    """
    选出32支晋级球队
    返回: {"A1": "Argentina", "A2": "Australia", "A3": "Denmark", ...}
    """
    advancing = {}

    # 每组前2名直接晋级
    for gr in group_results:
        gname = gr["group"]
        rankings = gr["rankings"]
        if len(rankings) >= 1:
            advancing[f"{gname}1"] = rankings[0][0]  # 第1名
        if len(rankings) >= 2:
            advancing[f"{gname}2"] = rankings[1][0]  # 第2名

    # 收集所有第3名，按积分/净胜球排序选前8
    third_places = []
    for gr in group_results:
        gname = gr["group"]
        rankings = gr["rankings"]
        if len(rankings) >= 3:
            team, pts, w, d, l, gf, ga, gd = rankings[2]
            third_places.append((team, pts, gd, gf, gname))

    # 排序选前8
    third_places.sort(key=lambda x: (x[1], x[2], x[3]), reverse=True)
    for i, (team, pts, gd, gf, gname) in enumerate(third_places[:8]):
        advancing[f"{gname}3"] = team

    return advancing
