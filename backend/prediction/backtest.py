"""
回测验证框架模块
负责: 用历史世界杯数据验证预测准确度
改进版: 包含小组赛阶段模拟 + 正确淘汰赛种子排位
"""
import random
import logging
from collections import defaultdict

from storage.database import db
from prediction.constants import HISTORICAL_CHAMPIONS
from prediction.elo import build_elo_ratings
from prediction.poisson import simulate_single_match

logger = logging.getLogger(__name__)


def _simulate_group_stage(
    teams_32: list[str],
    elo_ratings: dict[str, float],
    form_factor: dict[str, float],
    penalty_record: dict[str, dict],
) -> list[str]:
    """
    模拟小组赛阶段: 8组×4队循环赛，每组前2名晋级16强
    返回16支晋级球队（按小组名次排列，用于淘汰赛种子）
    """
    group_winners = []
    group_runners = []

    for g in range(8):
        group = teams_32[g * 4:(g + 1) * 4]
        points = {t: 0 for t in group}
        goal_diff = {t: 0 for t in group}

        # 循环赛: 6场
        pairs = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]
        for i, j in pairs:
            ga, gb, _ = simulate_single_match(
                group[i], group[j], elo_ratings, form_factor,
                penalty_record, allow_draw=True
            )
            goal_diff[group[i]] += ga - gb
            goal_diff[group[j]] += gb - ga
            if ga > gb:
                points[group[i]] += 3
            elif gb > ga:
                points[group[j]] += 3
            else:
                points[group[i]] += 1
                points[group[j]] += 1

        # 排序: 积分 > 净胜球 > 随机
        ranked = sorted(
            group,
            key=lambda t: (points[t], goal_diff[t]),
            reverse=True
        )
        group_winners.append(ranked[0])
        group_runners.append(ranked[1])

    # 返回16队: 先8个小组第一，再8个小组第二（按实力排序）
    return group_winners + group_runners


def _knockout_seed(teams_16: list[str]) -> list[str]:
    """
    标准淘汰赛种子排位（避免强队过早相遇）
    标准种子: 1v16, 8v9, 4v13, 5v12, 2v15, 7v10, 3v14, 6v11
    teams_16: 按实力排序（0=最强）
    """
    if len(teams_16) < 16:
        return teams_16

    seed_order = [0, 15, 7, 8, 3, 12, 4, 11, 1, 14, 6, 9, 2, 13, 5, 10]
    return [teams_16[i] for i in seed_order]


async def run_backtest(
    build_matrices_fn,
    calc_form_factor_fn,
    build_penalty_record_fn,
    get_state_fn,
    set_state_fn,
    years: list[int] = None,
    n_simulations: int = 2000,
) -> dict:
    """
    回测验证框架（改进版）
    包含小组赛阶段模拟 + 正确淘汰赛种子排位

    参数:
        build_matrices_fn: callable(matches) -> (win_matrix, draw_matrix, team_strength, pair_total_weight)
        calc_form_factor_fn: callable(matches, team_strength) -> form_factor
        build_penalty_record_fn: callable(matches) -> penalty_record
        get_state_fn: callable() -> dict (当前引擎状态快照)
        set_state_fn: callable(state_dict) -> None (恢复引擎状态)
        years: 回测年份列表
        n_simulations: 每届模拟次数
    """
    if years is None:
        years = [2022, 2018, 2014, 2010, 2006]

    logger.info(f"[回测] 开始回测验证，年份: {years}，每届模拟 {n_simulations} 次")
    results = []

    for year in years:
        actual_champion = HISTORICAL_CHAMPIONS.get(year)
        if not actual_champion:
            continue

        # 获取该年之前的历史比赛
        async with db.conn.execute(
            "SELECT * FROM historical_matches WHERE home_score IS NOT NULL AND year < ?",
            (year,)
        ) as cursor:
            columns = [d[0] for d in cursor.description]
            rows = await cursor.fetchall()
        past_matches = [dict(zip(columns, row)) for row in rows]

        if len(past_matches) < 50:
            results.append({
                "year": year,
                "actual_champion": actual_champion,
                "predicted_champion": "N/A",
                "hit": False,
                "top3_hit": False,
                "top5_hit": False,
                "note": f"历史数据不足({len(past_matches)}场)",
            })
            continue

        # 保存当前状态
        saved_state = get_state_fn()

        # 用历史数据临时重建状态（Elo使用当前回测年份作为参考）
        win_matrix, draw_matrix, team_strength, pair_total_weight = build_matrices_fn(past_matches)
        elo_ratings = build_elo_ratings(past_matches, current_year=year)
        penalty_record = build_penalty_record_fn(past_matches)
        form_factor = calc_form_factor_fn(past_matches, team_strength)

        # 完整模拟: 小组赛 + 淘汰赛
        champion_counts = defaultdict(int)
        for _ in range(n_simulations):
            # 选 32 强（按实力排序）
            teams = sorted(
                team_strength.keys(),
                key=lambda t: team_strength.get(t, 0) * form_factor.get(t, 1.0),
                reverse=True
            )[:32]

            # 小组赛阶段: 8组×4队，每组前2晋级
            teams_16 = _simulate_group_stage(
                teams, elo_ratings, form_factor, penalty_record
            )

            # 标准种子排位后进行淘汰赛
            seeded = _knockout_seed(teams_16)

            # 模拟淘汰赛
            current = seeded
            while len(current) > 1:
                next_round = []
                for i in range(0, len(current) - 1, 2):
                    _, _, winner = simulate_single_match(
                        current[i], current[i + 1],
                        elo_ratings, form_factor, penalty_record,
                        allow_draw=False,
                    )
                    next_round.append(winner)
                current = next_round
            if current:
                champion_counts[current[0]] += 1

        # 找预测冠军
        predicted = max(champion_counts, key=champion_counts.get) if champion_counts else "N/A"
        predicted_prob = champion_counts.get(predicted, 0) / n_simulations * 100
        actual_prob = champion_counts.get(actual_champion, 0) / n_simulations * 100

        # 排名列表
        ranked_teams = sorted(
            champion_counts.items(), key=lambda x: x[1], reverse=True
        )
        actual_rank = -1
        for idx, (team, _) in enumerate(ranked_teams):
            if team == actual_champion:
                actual_rank = idx + 1
                break

        # 恢复原始状态
        set_state_fn(saved_state)

        hit = (predicted == actual_champion)
        top3_hit = actual_rank > 0 and actual_rank <= 3
        top5_hit = actual_rank > 0 and actual_rank <= 5
        results.append({
            "year": year,
            "actual_champion": actual_champion,
            "predicted_champion": predicted,
            "predicted_probability": round(predicted_prob, 1),
            "actual_champion_probability": round(actual_prob, 1),
            "actual_champion_rank": actual_rank,
            "hit": hit,
            "top3_hit": top3_hit,
            "top5_hit": top5_hit,
            "past_matches_used": len(past_matches),
        })

        logger.info(
            f"  {year}: 实际={actual_champion}, 预测={predicted}"
            f" ({predicted_prob:.1f}%), 实际排名#{actual_rank}"
            f" {'✓命中' if hit else ('◇Top3' if top3_hit else '✗未命中')}"
        )

    valid_results = [r for r in results if r.get("actual_champion_rank", 0) > 0]
    hit_count = sum(1 for r in results if r["hit"])
    top3_count = sum(1 for r in results if r.get("top3_hit"))
    top5_count = sum(1 for r in results if r.get("top5_hit"))
    avg_actual_rank = sum(
        r["actual_champion_rank"] for r in valid_results
    ) / max(1, len(valid_results))

    return {
        "years_tested": len(results),
        "hits": hit_count,
        "hit_rate": round(hit_count / len(results) * 100, 1) if results else 0,
        "top3_hits": top3_count,
        "top3_hit_rate": round(top3_count / len(results) * 100, 1) if results else 0,
        "top5_hits": top5_count,
        "top5_hit_rate": round(top5_count / len(results) * 100, 1) if results else 0,
        "avg_actual_champion_rank": round(avg_actual_rank, 1),
        "details": results,
        "note": "回测包含小组赛 + 16强淘汰赛完整模拟",
    }
