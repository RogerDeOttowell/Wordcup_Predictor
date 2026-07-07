"""
回测验证框架模块
负责: 用历史世界杯数据验证预测准确度
"""
import random
import logging
from collections import defaultdict

from storage.database import db
from prediction.constants import HISTORICAL_CHAMPIONS
from prediction.elo import build_elo_ratings
from prediction.poisson import simulate_single_match

logger = logging.getLogger(__name__)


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
    回测验证框架
    用历史世界杯数据验证预测准确度
    对每届世界杯: 仅用该年之前的数据建模，模拟N次，看冠军是否命中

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
                "note": f"历史数据不足({len(past_matches)}场)",
            })
            continue

        # 保存当前状态
        saved_state = get_state_fn()

        # 用历史数据临时重建状态
        win_matrix, draw_matrix, team_strength, pair_total_weight = build_matrices_fn(past_matches)
        elo_ratings = build_elo_ratings(past_matches)
        penalty_record = build_penalty_record_fn(past_matches)
        form_factor = calc_form_factor_fn(past_matches, team_strength)

        # 简化模拟: 直接做N次单场淘汰赛（近似）
        champion_counts = defaultdict(int)
        for _ in range(n_simulations):
            # 选16强
            teams = sorted(
                team_strength.keys(),
                key=lambda t: team_strength.get(t, 0) * form_factor.get(t, 1.0),
                reverse=True
            )[:16]
            random.shuffle(teams)

            # 模拟淘汰赛
            current = teams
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

        # 恢复原始状态
        set_state_fn(saved_state)

        hit = (predicted == actual_champion)
        results.append({
            "year": year,
            "actual_champion": actual_champion,
            "predicted_champion": predicted,
            "predicted_probability": round(predicted_prob, 1),
            "actual_champion_probability": round(actual_prob, 1),
            "actual_champion_rank": sorted(
                champion_counts.items(), key=lambda x: x[1], reverse=True
            ).index((actual_champion, champion_counts.get(actual_champion, 0))) + 1
            if actual_champion in champion_counts else -1,
            "hit": hit,
            "past_matches_used": len(past_matches),
        })

        logger.info(
            f"  {year}: 实际={actual_champion}, 预测={predicted}"
            f" ({predicted_prob:.1f}%), {'✓命中' if hit else '✗未命中'}"
        )

    hit_count = sum(1 for r in results if r["hit"])
    avg_actual_rank = sum(
        r.get("actual_champion_rank", 0) for r in results if r.get("actual_champion_rank", 0) > 0
    ) / max(1, sum(1 for r in results if r.get("actual_champion_rank", 0) > 0))

    return {
        "years_tested": len(results),
        "hits": hit_count,
        "hit_rate": round(hit_count / len(results) * 100, 1) if results else 0,
        "avg_actual_champion_rank": round(avg_actual_rank, 1),
        "details": results,
        "note": "回测使用简化淘汰赛模型（16强），仅供算法验证参考",
    }
