"""
世界杯预测Agent - 蒙特卡洛模拟预测引擎

算法核心:
1. Elo评分体系: 从全局历史比赛计算球队实力评分
2. 配对数据+Elo置信度混合: 样本多信配对，样本少信Elo
3. 模拟小组赛: 48队12组 → 循环赛 → 积分排名
4. 晋级规则: 每组前2名(24队) + 8支最佳第3名 = 32强
5. 模拟淘汰赛: R32 → R16 → QF → SF → Final（含点球大战概率修正）
6. 蒙特卡洛循环 N 次，统计各队夺冠概率
7. 动态状态因子 + 东道主优势 + 回测验证框架
"""
import asyncio
import random
import math
import logging
import time
from collections import defaultdict
from storage.database import db

logger = logging.getLogger(__name__)

# 2026世界杯小组分组
GROUPS_2026 = [
    {"name": "A", "teams": ["United States", "Morocco", "Scotland", "Burkina Faso"]},
    {"name": "B", "teams": ["Argentina", "Australia", "Denmark", "New Zealand"]},
    {"name": "C", "teams": ["Mexico", "Ecuador", "Venezuela", "Honduras"]},
    {"name": "D", "teams": ["France", "Colombia", "Paraguay", "New Caledonia"]},
    {"name": "E", "teams": ["Brazil", "Netherlands", "Palestine", "Costa Rica"]},
    {"name": "F", "teams": ["Spain", "Croatia", "Bolivia", "El Salvador"]},
    {"name": "G", "teams": ["Portugal", "Egypt", "Iran", "Uruguay"]},
    {"name": "H", "teams": ["Germany", "Curacao", "Ivory Coast", "Japan"]},
    {"name": "I", "teams": ["Italy", "Norway", "Ghana", "Haiti"]},
    {"name": "J", "teams": ["England", "Peru", "Albania", "Tunisia"]},
    {"name": "K", "teams": ["Belgium", "South Korea", "Cameroon", "Guatemala"]},
    {"name": "L", "teams": ["Chile", "Canada", "Switzerland", "Qatar"]},
]

# 小组赛对阵模板（4队循环，共6场）
GROUP_MATCH_PAIRS = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]

# 2026淘汰赛 R32 签表（32队，用小组别名索引）
# 每组前2名(24) + 8支最佳第3名 = 32强
R32_BRACKET_KEYS = [
    "A1", "C3", "E1", "D2",
    "B1", "F3", "G1", "I3",
    "D1", "A3", "F1", "B2",
    "E2", "K2", "H1", "J1",
    "C1", "G3", "I1", "L2",
    "G2", "B3", "J2", "E3",
    "F2", "A2", "H2", "K1",
    "D3", "L1", "C2", "I2",
]


# 2026世界杯东道主
HOSTS_2026 = {"United States", "Mexico", "Canada"}

# 各大洲足联归属
CONFEDERATION_MAP = {
    # UEFA (欧洲)
    "France": "UEFA", "Germany": "UEFA", "England": "UEFA", "Spain": "UEFA",
    "Portugal": "UEFA", "Netherlands": "UEFA", "Belgium": "UEFA", "Italy": "UEFA",
    "Croatia": "UEFA", "Denmark": "UEFA", "Switzerland": "UEFA", "Norway": "UEFA",
    "Scotland": "UEFA", "Albania": "UEFA",
    # CONMEBOL (南美)
    "Argentina": "CONMEBOL", "Brazil": "CONMEBOL", "Colombia": "CONMEBOL",
    "Uruguay": "CONMEBOL", "Chile": "CONMEBOL", "Ecuador": "CONMEBOL",
    "Paraguay": "CONMEBOL", "Venezuela": "CONMEBOL", "Peru": "CONMEBOL",
    "Bolivia": "CONMEBOL",
    # CONCACAF (中北美)
    "United States": "CONCACAF", "Mexico": "CONCACAF", "Canada": "CONCACAF",
    "Costa Rica": "CONCACAF", "Honduras": "CONCACAF", "El Salvador": "CONCACAF",
    "Guatemala": "CONCACAF", "Curacao": "CONCACAF", "Haiti": "CONCACAF",
    # CAF (非洲)
    "Morocco": "CAF", "Egypt": "CAF", "Tunisia": "CAF", "Cameroon": "CAF",
    "Ghana": "CAF", "Ivory Coast": "CAF", "Burkina Faso": "CAF",
    # AFC (亚洲)
    "Japan": "AFC", "South Korea": "AFC", "Iran": "AFC", "Australia": "AFC",
    "Palestine": "AFC", "Qatar": "AFC",
    # OFC (大洋洲)
    "New Zealand": "OFC", "New Caledonia": "OFC",
}

# 历届世界杯冠军（用于回测验证）
HISTORICAL_CHAMPIONS = {
    2022: "Argentina",
    2018: "France",
    2014: "Germany",
    2010: "Spain",
    2006: "Italy",
    2002: "Brazil",
    1998: "France",
    1994: "Brazil",
    1990: "Germany",
    1986: "Argentina",
    1982: "Italy",
    1978: "Argentina",
    1974: "Germany",
    1970: "Brazil",
    1966: "England",
    1962: "Brazil",
    1958: "Brazil",
    1954: "Germany",
    1950: "Uruguay",
    1938: "Italy",
    1934: "Italy",
    1930: "Uruguay",
}


class PredictionEngine:
    """蒙特卡洛模拟预测引擎"""

    def __init__(self):
        self.win_matrix: dict[str, dict[str, float]] = {}
        self.draw_matrix: dict[str, dict[str, float]] = {}
        self.team_strength: dict[str, float] = {}
        self.form_factor: dict[str, float] = {}  # 动态状态因子
        self.elo_ratings: dict[str, float] = {}  # Elo评分
        self.pair_total_weight: dict[tuple, float] = {}  # 配对总权重(用于置信度)
        self.penalty_record: dict[str, dict] = {}  # 球队点球记录 {team: {"w": x, "l": y}}
        self._loaded = False
        # 模拟结果缓存
        self._cache: dict[int, dict] = {}  # {n_simulations: result}
        self._cache_version: int = 0  # 数据版本号，load_data 时递增
        self._cache_hits: int = 0
        self._cache_misses: int = 0
        # 赛中动态更新状态
        self.live_results: list[dict] = []        # 已录入的赛事结果
        self.live_elo: dict[str, float] | None = None  # 赛中 Elo（叠加实际结果更新）

    async def load_data(self):
        """从数据库加载历史数据并构建胜率矩阵"""
        logger.info("[预测引擎v3.4] 正在加载历史比赛数据...")

        # 获取所有比赛（仅已完成的，有比分的）
        async with db.conn.execute(
            "SELECT * FROM historical_matches WHERE home_score IS NOT NULL"
        ) as cursor:
            columns = [d[0] for d in cursor.description]
            rows = await cursor.fetchall()

        matches = [dict(zip(columns, row)) for row in rows]

        logger.info(f"[预测引擎v3.4] 加载了 {len(matches)} 场历史比赛")

        # 构建胜率矩阵
        self._build_matrices(matches)
        # 构建 Elo 评分
        self._build_elo_ratings(matches)
        # 构建点球记录
        self._build_penalty_record(matches)
        # 计算动态状态因子
        self._calc_form_factor(matches)
        self._loaded = True

        # 数据变更后清除缓存
        self._cache.clear()
        self._cache_version += 1

        logger.info(f"[预测引擎v3.4] 胜率矩阵构建完成，覆盖 {len(self.team_strength)} 支球队")
        logger.info(f"[预测引擎v3.4] Elo评分构建完成，覆盖 {len(self.elo_ratings)} 支球队")
        logger.info(f"[预测引擎v3.4] 点球记录构建完成，覆盖 {len(self.penalty_record)} 支球队")
        logger.info(f"[预测引擎v3.4] 缓存已清除，版本号={self._cache_version}")

    def invalidate_cache(self):
        """手动清除模拟缓存（数据刷新后调用）"""
        count = len(self._cache)
        self._cache.clear()
        self._cache_version += 1
        logger.info(f"[预测引擎] 缓存已手动清除，清除 {count} 条，版本号={self._cache_version}")

    def _build_matrices(self, matches: list[dict]):
        """构建两两胜率矩阵，带年份衰减权重"""
        # 统计每对球队之间的历史战绩
        pair_stats: dict[tuple, dict] = defaultdict(lambda: {
            "a_win": 0, "b_win": 0, "draw": 0, "total_weight": 0
        })

        current_year = 2026

        for m in matches:
            year = m.get("year", 2022)
            home = m["home_team"]
            away = m["away_team"]
            hs, as_ = m["home_score"], m["away_score"]
            hp, ap = m.get("home_pen"), m.get("away_pen")

            if hs is None or as_ is None:
                continue

            # 年份衰减权重：越近的比赛权重越高
            years_ago = current_year - year
            if years_ago <= 0:
                w_year = 1.0
            elif years_ago <= 4:
                w_year = 0.8   # 上一届
            elif years_ago <= 8:
                w_year = 0.6   # 两届前
            else:
                w_year = 0.4   # 更早

            # 阶段权重：淘汰赛比小组赛更有参考价值
            stage = m.get("stage", "Group")
            stage_weights = {
                "Group": 1.0, "R16": 1.1, "QF": 1.2,
                "SF": 1.3, "Final": 1.5, "3rdPlace": 1.0,
                "Continental": 0.8, "Qualifier": 0.5, "Friendly": 0.3,
            }
            w_stage = stage_weights.get(stage, 1.0)

            weight = w_year * w_stage

            # 确保配对键有序
            pair_key = tuple(sorted([home, away]))
            stats = pair_stats[pair_key]
            stats["total_weight"] += weight

            # 判断胜负
            if hs > as_:
                if home == pair_key[0]:
                    stats["a_win"] += weight
                else:
                    stats["b_win"] += weight
            elif hs < as_:
                if home == pair_key[0]:
                    stats["b_win"] += weight
                else:
                    stats["a_win"] += weight
            else:
                # 平局看点球
                if hp is not None and ap is not None:
                    if hp > ap:
                        if home == pair_key[0]:
                            stats["a_win"] += weight
                        else:
                            stats["b_win"] += weight
                    elif ap > hp:
                        if home == pair_key[0]:
                            stats["b_win"] += weight
                        else:
                            stats["a_win"] += weight
                    else:
                        stats["draw"] += weight
                else:
                    stats["draw"] += weight

        # 构建胜率矩阵
        self.win_matrix = defaultdict(lambda: defaultdict(float))
        self.draw_matrix = defaultdict(lambda: defaultdict(float))
        team_total_weight = defaultdict(float)

        for (team_a, team_b), stats in pair_stats.items():
            total = stats["total_weight"]
            if total == 0:
                continue

            p_a_win = stats["a_win"] / total
            p_b_win = stats["b_win"] / total
            p_draw = stats["draw"] / total

            self.win_matrix[team_a][team_b] = p_a_win
            self.win_matrix[team_b][team_a] = p_b_win
            self.draw_matrix[team_a][team_b] = p_draw
            self.draw_matrix[team_b][team_a] = p_draw

            team_total_weight[team_a] += total
            team_total_weight[team_b] += total

        # 计算球队综合强度（用于无直接交锋数据时的回退）
        max_weight = max(team_total_weight.values()) if team_total_weight else 1
        self.team_strength = {
            team: w / max_weight for team, w in team_total_weight.items()
        }

        # 记录配对总权重（用于置信度混合）
        self.pair_total_weight = {
            pair: stats["total_weight"] for pair, stats in pair_stats.items()
        }

    def _calc_form_factor(self, matches: list[dict]):
        """
        计算球队动态状态因子
        近期表现越好的球队，form_factor 越高（0.8~1.3）
        用最近一届世界杯的胜率来衡量
        """
        # 找最近有数据的年份
        years = set(m.get("year", 0) for m in matches)
        if not years:
            return
        latest_year = max(years)

        # 统计最近一届每队的表现
        latest_matches = [m for m in matches if m.get("year") == latest_year]
        team_perf: dict[str, dict] = defaultdict(lambda: {"w": 0, "l": 0, "d": 0})

        for m in latest_matches:
            home, away = m["home_team"], m["away_team"]
            hs, as_ = m["home_score"], m["away_score"]
            hp, ap = m.get("home_pen"), m.get("away_pen")
            if hs is None or as_ is None:
                continue

            # 判断胜负
            if hs > as_:
                team_perf[home]["w"] += 1
                team_perf[away]["l"] += 1
            elif hs < as_:
                team_perf[away]["w"] += 1
                team_perf[home]["l"] += 1
            else:
                if hp is not None and ap is not None:
                    if hp > ap:
                        team_perf[home]["w"] += 1
                        team_perf[away]["l"] += 1
                    elif ap > hp:
                        team_perf[away]["w"] += 1
                        team_perf[home]["l"] += 1
                    else:
                        team_perf[home]["d"] += 1
                        team_perf[away]["d"] += 1
                else:
                    team_perf[home]["d"] += 1
                    team_perf[away]["d"] += 1

        # 计算 form_factor: 胜率映射到 [0.8, 1.3]
        for team, perf in team_perf.items():
            total = perf["w"] + perf["l"] + perf["d"]
            if total == 0:
                self.form_factor[team] = 1.0
                continue
            win_rate = perf["w"] / total
            # 胜率 0% -> 0.8, 50% -> 1.0, 100% -> 1.3
            self.form_factor[team] = 0.8 + win_rate * 0.5

        # 没有最近数据的球队给默认值
        for team in self.team_strength:
            if team not in self.form_factor:
                self.form_factor[team] = 1.0

        logger.info(f"[预测引擎] 动态状态因子计算完成 (基于{latest_year}年数据)")

    def _build_elo_ratings(self, matches: list[dict]):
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
        INITIAL_ELO = 1500
        DECAY_FACTOR = 0.95  # 每届未参赛球队Elo向均值回归5%
        BASE_K = {
            "Group": 20, "R16": 30, "QF": 40,
            "SF": 50, "Final": 60, "3rdPlace": 20,
            "Continental": 25, "Qualifier": 15, "Friendly": 10,
        }
        # 淘汰赛阶段集合
        KNOCKOUT_STAGES = {"R16", "QF", "SF", "Final", "3rdPlace"}

        # 收集所有参赛球队
        all_teams = set()
        for m in matches:
            all_teams.add(m["home_team"])
            all_teams.add(m["away_team"])

        # 初始化评分
        elo = {team: INITIAL_ELO for team in all_teams}

        # 按年份分组处理
        years = sorted(set(m.get("year", 2022) for m in matches))
        current_year = 2026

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
                k_base = BASE_K.get(stage, 20)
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
                if hs > as_:
                    s_home, s_away = 1.0, 0.0
                elif hs < as_:
                    s_home, s_away = 0.0, 1.0
                else:
                    if hp is not None and ap is not None:
                        if hp > ap:
                            s_home, s_away = 1.0, 0.0
                        elif ap > hp:
                            s_home, s_away = 0.0, 1.0
                        else:
                            s_home, s_away = 0.5, 0.5
                    else:
                        s_home, s_away = 0.5, 0.5

                # 更新评分（加入净胜球乘数 G）
                elo[home] = r_home + k * g * (s_home - e_home)
                elo[away] = r_away + k * g * (s_away - e_away)

            # === 衰退机制：未参赛球队 Elo 向均值回归 ===
            for team in all_teams:
                if team not in teams_this_year:
                    elo[team] = INITIAL_ELO + (elo[team] - INITIAL_ELO) * DECAY_FACTOR

        self.elo_ratings = elo

        # 输出Top10 Elo评分
        sorted_elo = sorted(elo.items(), key=lambda x: x[1], reverse=True)
        logger.info("[预测引擎] Elo Top10:")
        for i, (team, rating) in enumerate(sorted_elo[:10], 1):
            logger.info(f"  {i}. {team}: {rating:.0f}")

    def _build_penalty_record(self, matches: list[dict]):
        """从历史点球数据构建球队点球记录"""
        record: dict[str, dict] = defaultdict(lambda: {"w": 0, "l": 0})

        for m in matches:
            hp, ap = m.get("home_pen"), m.get("away_pen")
            if hp is None or ap is None:
                continue
            home, away = m["home_team"], m["away_team"]
            if hp > ap:
                record[home]["w"] += 1
                record[away]["l"] += 1
            elif ap > hp:
                record[away]["w"] += 1
                record[home]["l"] += 1

        self.penalty_record = dict(record)
        logger.info(f"[预测引擎] 点球记录: {len(self.penalty_record)} 支球队有记录")

    def _elo_to_prob(self, team_a: str, team_b: str) -> tuple[float, float, float]:
        """从 Elo 评分计算 A胜/B胜/平 概率"""
        r_a = self.elo_ratings.get(team_a, 1500)
        r_b = self.elo_ratings.get(team_b, 1500)

        e_a = 1.0 / (1.0 + 10.0 ** ((r_b - r_a) / 400.0))
        e_b = 1.0 - e_a

        elo_diff = abs(r_a - r_b)
        p_draw = max(0.12, 0.32 - elo_diff * 0.002)

        p_a = e_a * (1.0 - p_draw)
        p_b = e_b * (1.0 - p_draw)

        return p_a, p_b, p_draw

    def _get_pair_confidence(self, team_a: str, team_b: str) -> float:
        """计算配对数据的置信度，基于历史交锋次数"""
        pair_key = tuple(sorted([team_a, team_b]))
        total_weight = self.pair_total_weight.get(pair_key, 0)
        confidence = total_weight / (total_weight + 1.2)
        return min(1.0, confidence)

    def _get_confederation_bonus(self, team_a: str, team_b: str) -> tuple[float, float]:
        """同洲对决修正 — 数据校准表明差异 <1%，不做额外加成"""
        return 1.0, 1.0

    def _get_host_bonus(self, team: str) -> float:
        """东道主优势加成 (数据驱动，折中估计 x1.20)"""
        if team in HOSTS_2026:
            return 1.20
        return 1.0

    def _get_match_prob(self, team_a: str, team_b: str, is_knockout: bool = False) -> tuple[float, float, float]:
        """
        获取A胜/B胜/平的概率
        Elo评分 + 配对数据混合 + 动态状态因子 + 东道主优势
        """
        elo_p_a, elo_p_b, elo_p_d = self._elo_to_prob(team_a, team_b)
        confidence = self._get_pair_confidence(team_a, team_b)

        if team_a in self.win_matrix and team_b in self.win_matrix[team_a]:
            pair_p_a = self.win_matrix[team_a][team_b]
            pair_p_b = self.win_matrix[team_b][team_a]
            pair_p_d = self.draw_matrix.get(team_a, {}).get(team_b, 0.2)

            p_a = confidence * pair_p_a + (1 - confidence) * elo_p_a
            p_b = confidence * pair_p_b + (1 - confidence) * elo_p_b
            p_d = confidence * pair_p_d + (1 - confidence) * elo_p_d
        else:
            p_a, p_b, p_d = elo_p_a, elo_p_b, elo_p_d

        form_a = self.form_factor.get(team_a, 1.0)
        form_b = self.form_factor.get(team_b, 1.0)
        p_a *= form_a
        p_b *= form_b

        bonus_a, bonus_b = self._get_confederation_bonus(team_a, team_b)
        p_a *= bonus_a
        p_b *= bonus_b

        p_a *= self._get_host_bonus(team_a)
        p_b *= self._get_host_bonus(team_b)

        if is_knockout:
            p_d_knockout = 0.25
            total_ab = p_a + p_b
            if total_ab > 0:
                p_a = p_a / total_ab * (1.0 - p_d_knockout)
                p_b = p_b / total_ab * (1.0 - p_d_knockout)
            else:
                p_a = (1.0 - p_d_knockout) / 2
                p_b = (1.0 - p_d_knockout) / 2
            p_d = p_d_knockout
        else:
            total = p_a + p_b + p_d
            if total > 0:
                p_a /= total
                p_b /= total
                p_d /= total

        return p_a, p_b, p_d

    def _simulate_group_stage(self) -> list[dict]:
        """模拟小组赛，返回各组积分排名"""
        group_results = []

        for group in GROUPS_2026:
            teams = group["teams"]
            table = {t: [0, 0, 0, 0, 0, 0, 0] for t in teams}

            for i, j in GROUP_MATCH_PAIRS:
                if i >= len(teams) or j >= len(teams):
                    continue
                team_a, team_b = teams[i], teams[j]
                ga, gb, _ = self._simulate_single_match(team_a, team_b, allow_draw=True)

                table[team_a][4] += ga
                table[team_a][5] += gb
                table[team_a][6] += ga - gb
                table[team_b][4] += gb
                table[team_b][5] += ga
                table[team_b][6] += gb - ga

                if ga > gb:
                    table[team_a][0] += 3
                    table[team_a][1] += 1
                    table[team_b][3] += 1
                elif ga < gb:
                    table[team_b][0] += 3
                    table[team_b][1] += 1
                    table[team_a][3] += 1
                else:
                    table[team_a][0] += 1
                    table[team_a][2] += 1
                    table[team_b][0] += 1
                    table[team_b][2] += 1

            rankings = sorted(
                [(team, *stats) for team, stats in table.items()],
                key=lambda x: (x[1], x[7], x[4]),
                reverse=True
            )
            group_results.append({
                "group": group["name"],
                "rankings": rankings,
            })

        return group_results

    def _select_advancing_teams(self, group_results: list[dict]) -> dict[str, str]:
        """选出32支晋级球队"""
        advancing = {}

        for gr in group_results:
            gname = gr["group"]
            rankings = gr["rankings"]
            if len(rankings) >= 1:
                advancing[f"{gname}1"] = rankings[0][0]
            if len(rankings) >= 2:
                advancing[f"{gname}2"] = rankings[1][0]

        third_places = []
        for gr in group_results:
            gname = gr["group"]
            rankings = gr["rankings"]
            if len(rankings) >= 3:
                team, pts, w, d, l, gf, ga, gd = rankings[2]
                third_places.append((team, pts, gd, gf, gname))

        third_places.sort(key=lambda x: (x[1], x[2], x[3]), reverse=True)
        for i, (team, pts, gd, gf, gname) in enumerate(third_places[:8]):
            advancing[f"{gname}3"] = team

        return advancing

    def _poisson_sample(self, lam: float) -> int:
        """泊松分布采样 (Knuth算法)"""
        lam = max(0.1, lam)
        L = math.exp(-lam)
        k = 0
        p = 1.0
        while p > L:
            k += 1
            p *= random.random()
        return k - 1

    def _simulate_single_match(self, team_a: str, team_b: str, allow_draw: bool = True) -> tuple[int, int, str | None]:
        """模拟单场比赛 — 泊松进球模型"""
        BASE_LAM = 1.4

        elo_a = self.elo_ratings.get(team_a, 1500)
        elo_b = self.elo_ratings.get(team_b, 1500)
        elo_diff = (elo_a - elo_b) / 400.0

        form_a = self.form_factor.get(team_a, 1.0)
        form_b = self.form_factor.get(team_b, 1.0)

        host_a = 1.08 if team_a in HOSTS_2026 else 1.0
        host_b = 1.08 if team_b in HOSTS_2026 else 1.0

        elo_adj = max(-0.4, min(0.4, elo_diff * 0.12))
        lam_a = BASE_LAM * (1.0 + elo_adj) * form_a * host_a
        lam_b = BASE_LAM * (1.0 - elo_adj) * form_b * host_b

        goals_a = self._poisson_sample(lam_a)
        goals_b = self._poisson_sample(lam_b)

        if goals_a > goals_b:
            return goals_a, goals_b, team_a
        elif goals_b > goals_a:
            return goals_a, goals_b, team_b
        else:
            if not allow_draw:
                winner = self._simulate_penalty_shootout(team_a, team_b)
                return goals_a, goals_b, winner
            return goals_a, goals_b, None

    def _simulate_penalty_shootout(self, team_a: str, team_b: str) -> str:
        """模拟点球大战 — Elo+状态+历史三维度综合"""
        elo_a = self.elo_ratings.get(team_a, 1500)
        elo_b = self.elo_ratings.get(team_b, 1500)
        form_a = self.form_factor.get(team_a, 1.0)
        form_b = self.form_factor.get(team_b, 1.0)

        p_elo_a = 1.0 / (1.0 + 10.0 ** ((elo_b - elo_a) / 400.0))
        p_form_a = form_a / (form_a + form_b)

        pen_a = self.penalty_record.get(team_a, {"w": 0, "l": 0})
        pen_b = self.penalty_record.get(team_b, {"w": 0, "l": 0})
        score_a = max(0.1, pen_a["w"] * 2.0 - pen_a["l"] * 0.5 + 1.0)
        score_b = max(0.1, pen_b["w"] * 2.0 - pen_b["l"] * 0.5 + 1.0)
        p_pen_a = score_a / (score_a + score_b)

        w_elo, w_form, w_pen = 0.60, 0.20, 0.20
        prob_a = w_elo * p_elo_a + w_form * p_form_a + w_pen * p_pen_a

        return team_a if random.random() < prob_a else team_b

    def _simulate_knockout_round(self, teams: list[str]) -> list[str]:
        """模拟一轮淘汰赛"""
        winners = []
        for i in range(0, len(teams) - 1, 2):
            _, _, winner = self._simulate_single_match(teams[i], teams[i + 1], allow_draw=False)
            winners.append(winner)
        return winners

    def _simulate_full_tournament(self) -> tuple[str, list[str], list[str]]:
        """模拟一届完整世界杯，返回: (冠军, 决赛队, 四强队)"""
        group_results = self._simulate_group_stage()
        advancing = self._select_advancing_teams(group_results)

        r32_teams = []
        for key in R32_BRACKET_KEYS:
            team = advancing.get(key, None)
            if team:
                r32_teams.append(team)

        while len(r32_teams) < 32:
            for key in sorted(advancing.keys()):
                if advancing[key] not in r32_teams:
                    r32_teams.append(advancing[key])
                    if len(r32_teams) >= 32:
                        break

        r16_teams = self._simulate_knockout_round(r32_teams)
        qf_teams = self._simulate_knockout_round(r16_teams)
        sf_teams = self._simulate_knockout_round(qf_teams)
        finalists = self._simulate_knockout_round(sf_teams)
        champion = self._simulate_knockout_round(finalists)

        return champion[0] if champion else "Unknown", finalists, sf_teams

    def _execute_simulations_sync(
        self, n_simulations: int
    ) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
        """同步模拟循环（在线程池中执行，不阻塞事件循环）"""
        champion_counts: dict[str, int] = defaultdict(int)
        final_counts: dict[str, int] = defaultdict(int)
        semifinal_counts: dict[str, int] = defaultdict(int)

        for sim_idx in range(n_simulations):
            if sim_idx > 0 and sim_idx % 2000 == 0:
                logger.info(f"  模拟进度: {sim_idx}/{n_simulations}")

            champion, finalists, sf_teams = self._simulate_full_tournament()
            champion_counts[champion] += 1
            for t in finalists:
                final_counts[t] += 1
            for t in sf_teams:
                semifinal_counts[t] += 1

        return champion_counts, final_counts, semifinal_counts

    async def run_simulation(self, n_simulations: int = 10000) -> dict:
        """运行蒙特卡洛模拟"""
        if not self._loaded:
            await self.load_data()

        if n_simulations in self._cache:
            cached = self._cache[n_simulations]
            self._cache_hits += 1
            logger.info(
                f"[预测引擎] 缓存命中 (n={n_simulations})，"
                f"命中率={self._cache_hits}/{self._cache_hits + self._cache_misses}"
            )
            result = {**cached}
            result["cached"] = True
            result["cache_version"] = self._cache_version
            return result

        self._cache_misses += 1
        logger.info(f"[预测引擎] 开始蒙特卡洛模拟，共 {n_simulations} 次...")

        champion_counts, final_counts, semifinal_counts = (
            await asyncio.to_thread(self._execute_simulations_sync, n_simulations)
        )

        teams_result = []
        for team, count in sorted(champion_counts.items(), key=lambda x: x[1], reverse=True):
            prob = count / n_simulations * 100
            teams_result.append({
                "team": team,
                "probability": round(prob, 2),
                "championships": count,
                "finals": final_counts.get(team, 0),
                "semifinals": semifinal_counts.get(team, 0),
            })

        logger.info(f"[预测引擎] 模拟完成！{n_simulations} 次，{len(teams_result)} 支球队有过夺冠记录")

        result_data = {
            "total_simulations": n_simulations,
            "teams_count": len(teams_result),
            "top_champion": teams_result[0]["team"] if teams_result else "N/A",
            "top_probability": teams_result[0]["probability"] if teams_result else 0,
            "teams": teams_result,
            "algorithm_version": "v3.4",
            "features": [
                "Elo评分体系(净胜球加权+衰退机制)",
                "泊松进球模型(动态λ基于Elo差值)",
                "点球大战综合模型(Elo+状态+历史)",
                "配对数据+Elo置信度混合",
                "动态状态因子(近期表现加权)",
            ],
            "cached": False,
            "cache_version": self._cache_version,
        }

        if n_simulations in (1000, 2000, 5000, 10000, 20000, 50000, 100000):
            self._cache[n_simulations] = result_data
            logger.info(f"[预测引擎] 结果已缓存 (n={n_simulations}, version={self._cache_version})")

        return result_data

    async def backtest(self, years: list[int] = None, n_simulations: int = 2000) -> dict:
        """回测验证框架 — 包含小组赛 + 淘汰赛完整模拟"""
        from prediction.elo import build_elo_ratings

        if not self._loaded:
            await self.load_data()

        if years is None:
            years = [2022, 2018, 2014, 2010, 2006]

        logger.info(f"[回测] 开始回测验证，年份: {years}，每届模拟 {n_simulations} 次")
        results = []

        for year in years:
            actual_champion = HISTORICAL_CHAMPIONS.get(year)
            if not actual_champion:
                continue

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
                    "hit": False, "top3_hit": False, "top5_hit": False,
                    "note": f"历史数据不足({len(past_matches)}场)",
                })
                continue

            # 保存当前状态
            saved_win = self.win_matrix
            saved_draw = self.draw_matrix
            saved_strength = self.team_strength
            saved_form = self.form_factor
            saved_elo = self.elo_ratings
            saved_pair_weight = self.pair_total_weight
            saved_penalty = self.penalty_record

            # 用历史数据临时重建
            self._build_matrices(past_matches)
            elo_ratings = build_elo_ratings(past_matches, current_year=year)
            self._build_penalty_record(past_matches)
            self._calc_form_factor(past_matches)

            # 完整模拟: 小组赛 + 淘汰赛
            champion_counts = defaultdict(int)
            for _ in range(n_simulations):
                teams = sorted(
                    self.team_strength.keys(),
                    key=lambda t: self.team_strength.get(t, 0) * self.form_factor.get(t, 1.0),
                    reverse=True
                )[:32]

                # === 小组赛阶段: 8组×4队循环赛 ===
                group_winners = []
                group_runners = []
                for g in range(8):
                    group = teams[g * 4:(g + 1) * 4]
                    pts = {t: 0 for t in group}
                    gd = {t: 0 for t in group}
                    pairs = [(0, 1), (2, 3), (0, 2), (1, 3), (0, 3), (1, 2)]
                    for i, j in pairs:
                        ga, gb, _ = self._simulate_single_match(
                            group[i], group[j], allow_draw=True
                        )
                        gd[group[i]] += ga - gb
                        gd[group[j]] += gb - ga
                        if ga > gb:
                            pts[group[i]] += 3
                        elif gb > ga:
                            pts[group[j]] += 3
                        else:
                            pts[group[i]] += 1
                            pts[group[j]] += 1
                    ranked = sorted(group, key=lambda t: (pts[t], gd[t]), reverse=True)
                    group_winners.append(ranked[0])
                    group_runners.append(ranked[1])

                teams_16 = group_winners + group_runners

                # === 标准种子排位 ===
                seed_order = [0, 15, 7, 8, 3, 12, 4, 11, 1, 14, 6, 9, 2, 13, 5, 10]
                seeded = [teams_16[i] for i in seed_order]

                # === 淘汰赛 ===
                current = seeded
                while len(current) > 1:
                    next_round = []
                    for i in range(0, len(current) - 1, 2):
                        _, _, winner = self._simulate_single_match(
                            current[i], current[i + 1], allow_draw=False
                        )
                        next_round.append(winner)
                    current = next_round
                if current:
                    champion_counts[current[0]] += 1

            predicted = max(champion_counts, key=champion_counts.get) if champion_counts else "N/A"
            predicted_prob = champion_counts.get(predicted, 0) / n_simulations * 100
            actual_prob = champion_counts.get(actual_champion, 0) / n_simulations * 100

            # 排名
            ranked_teams = sorted(
                champion_counts.items(), key=lambda x: x[1], reverse=True
            )
            actual_rank = -1
            for idx, (team, _) in enumerate(ranked_teams):
                if team == actual_champion:
                    actual_rank = idx + 1
                    break

            # 恢复原始状态
            self.win_matrix = saved_win
            self.draw_matrix = saved_draw
            self.team_strength = saved_strength
            self.form_factor = saved_form
            self.elo_ratings = saved_elo
            self.pair_total_weight = saved_pair_weight
            self.penalty_record = saved_penalty

            hit = (predicted == actual_champion)
            top3_hit = (0 < actual_rank <= 3)
            top5_hit = (0 < actual_rank <= 5)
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
                f" ({predicted_prob:.1f}%), 排名#{actual_rank}"
                f" {'✓命中' if hit else ('◇Top3' if top3_hit else '✗未命中')}"
            )

        valid = [r for r in results if r.get("actual_champion_rank", 0) > 0]
        hit_count = sum(1 for r in results if r["hit"])
        top3_count = sum(1 for r in results if r.get("top3_hit"))
        top5_count = sum(1 for r in results if r.get("top5_hit"))
        avg_actual_rank = sum(
            r["actual_champion_rank"] for r in valid
        ) / max(1, len(valid))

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

    def predict_match(self, team_a: str, team_b: str, n_simulations: int = 5000) -> dict:
        """预测单场比赛 — 返回胜平负概率、期望比分、最可能比分"""
        if not self._loaded:
            raise RuntimeError("预测引擎未加载")

        p_a, p_b, p_d = self._get_match_prob(team_a, team_b)

        # 计算期望进球数
        BASE_LAM = 1.4
        elo_a = self.elo_ratings.get(team_a, 1500)
        elo_b = self.elo_ratings.get(team_b, 1500)
        elo_diff = (elo_a - elo_b) / 400.0
        form_a = self.form_factor.get(team_a, 1.0)
        form_b = self.form_factor.get(team_b, 1.0)
        host_a = 1.08 if team_a in HOSTS_2026 else 1.0
        host_b = 1.08 if team_b in HOSTS_2026 else 1.0
        elo_adj = max(-0.4, min(0.4, elo_diff * 0.12))
        exp_goals_a = BASE_LAM * (1.0 + elo_adj) * form_a * host_a
        exp_goals_b = BASE_LAM * (1.0 - elo_adj) * form_b * host_b

        # 模拟 N 次统计最可能比分
        from collections import Counter
        score_counter: Counter = Counter()
        for _ in range(n_simulations):
            g_a = self._poisson_sample(exp_goals_a)
            g_b = self._poisson_sample(exp_goals_b)
            score_counter[(g_a, g_b)] += 1

        # Top 5 最可能比分
        top_scores = score_counter.most_common(5)
        top_scorelines = [
            {"score": f"{s[0]}-{s[1]}", "probability": round(c / n_simulations * 100, 1)}
            for s, c in top_scores
        ]

        return {
            "team_a": {"name": team_a, "elo": round(elo_a, 1)},
            "team_b": {"name": team_b, "elo": round(elo_b, 1)},
            "win_prob": {"team_a": round(p_a * 100, 1), "draw": round(p_d * 100, 1), "team_b": round(p_b * 100, 1)},
            "expected_goals": {"team_a": round(exp_goals_a, 2), "team_b": round(exp_goals_b, 2)},
            "predicted_score": f"{round(exp_goals_a)}-{round(exp_goals_b)}",
            "top_scorelines": top_scorelines,
            "n_simulations": n_simulations,
        }

    # ==================== 赛中动态更新 ====================

    async def load_live_results(self):
        """从数据库加载赛中结果并更新 live_elo"""
        self.live_results = await db.get_live_results()
        self._update_live_elo()
        # 清除缓存，因为 live 状态变了
        self._cache.clear()
        self._cache_version += 1
        logger.info(f"[预测引擎] 赛中结果已加载: {len(self.live_results)} 场，缓存已清除")

    def _update_live_elo(self):
        """基于赛中实际结果增量更新 Elo 评分"""
        if not self.elo_ratings:
            logger.warning("[预测引擎] Elo 未初始化，无法更新赛中 Elo")
            return

        # 以赛前 Elo 为基线
        live_elo = dict(self.elo_ratings)

        BASE_K = {
            "Group": 20, "R16": 30, "QF": 40,
            "SF": 50, "Final": 60, "3rdPlace": 20,
        }

        for r in self.live_results:
            home, away = r["home_team"], r["away_team"]
            hs, as_ = r.get("home_score"), r.get("away_score")
            hp, ap = r.get("home_pen"), r.get("away_pen")
            if hs is None or as_ is None:
                continue

            r_home = live_elo.get(home, 1500)
            r_away = live_elo.get(away, 1500)

            # 期望胜率
            e_home = 1.0 / (1.0 + 10.0 ** ((r_away - r_home) / 400.0))
            e_away = 1.0 - e_home

            # 实际结果
            if hs > as_:
                s_home, s_away = 1.0, 0.0
            elif hs < as_:
                s_home, s_away = 0.0, 1.0
            else:
                # 平局看点球
                if hp is not None and ap is not None:
                    if hp > ap:
                        s_home, s_away = 1.0, 0.0
                    elif ap > hp:
                        s_home, s_away = 0.0, 1.0
                    else:
                        s_home, s_away = 0.5, 0.5
                else:
                    s_home, s_away = 0.5, 0.5

            # 净胜球乘数 G
            gd = abs(hs - as_)
            if gd == 0:
                g = 1.0
            elif gd == 1:
                g = 1.0
            elif gd == 2:
                g = 1.25
            elif gd == 3:
                g = 1.5
            else:
                g = 1.75

            stage = r.get("stage", "Group")
            k = BASE_K.get(stage, 20)

            # 更新 Elo
            live_elo[home] = r_home + k * g * (s_home - e_home)
            live_elo[away] = r_away + k * g * (s_away - e_away)

        self.live_elo = live_elo
        logger.info(f"[预测引擎] 赛中 Elo 更新完成，基于 {len(self.live_results)} 场实际结果")

    def _simulate_live_group_stage(self) -> list[dict]:
        """混合模拟小组赛：已完赛用实际结果，未完赛用泊松模型"""
        # 构建已完成比赛索引: {(home, away): (hs, as)}
        completed = {}
        for r in self.live_results:
            if r.get("stage") == "Group":
                completed[(r["home_team"], r["away_team"])] = (
                    r["home_score"], r["away_score"]
                )

        group_results = []

        for group in GROUPS_2026:
            teams = group["teams"]
            table = {t: [0, 0, 0, 0, 0, 0, 0] for t in teams}

            for i, j in GROUP_MATCH_PAIRS:
                if i >= len(teams) or j >= len(teams):
                    continue
                team_a, team_b = teams[i], teams[j]

                # 检查是否有实际结果
                if (team_a, team_b) in completed:
                    ga, gb = completed[(team_a, team_b)]
                elif (team_b, team_a) in completed:
                    gb, ga = completed[(team_b, team_a)]
                else:
                    # 用泊松模型模拟
                    ga, gb, _ = self._simulate_single_match(team_a, team_b, allow_draw=True)

                # 积分计算
                table[team_a][4] += ga
                table[team_a][5] += gb
                table[team_a][6] += ga - gb
                table[team_b][4] += gb
                table[team_b][5] += ga
                table[team_b][6] += gb - ga

                if ga > gb:
                    table[team_a][0] += 3
                    table[team_a][1] += 1
                    table[team_b][3] += 1
                elif ga < gb:
                    table[team_b][0] += 3
                    table[team_b][1] += 1
                    table[team_a][3] += 1
                else:
                    table[team_a][0] += 1
                    table[team_a][2] += 1
                    table[team_b][0] += 1
                    table[team_b][2] += 1

            rankings = sorted(
                [(team, *stats) for team, stats in table.items()],
                key=lambda x: (x[1], x[7], x[4]),
                reverse=True
            )
            group_results.append({
                "group": group["name"],
                "rankings": rankings,
            })

        return group_results

    def _simulate_live_full_tournament(self) -> tuple[str, list[str], list[str]]:
        """模拟赛中锦标赛：小组赛混合实际+模拟，淘汰赛全模拟"""
        group_results = self._simulate_live_group_stage()
        advancing = self._select_advancing_teams(group_results)

        r32_teams = []
        for key in R32_BRACKET_KEYS:
            team = advancing.get(key, None)
            if team:
                r32_teams.append(team)

        while len(r32_teams) < 32:
            for key in sorted(advancing.keys()):
                if advancing[key] not in r32_teams:
                    r32_teams.append(advancing[key])
                    if len(r32_teams) >= 32:
                        break

        r16_teams = self._simulate_knockout_round(r32_teams)
        qf_teams = self._simulate_knockout_round(r16_teams)
        sf_teams = self._simulate_knockout_round(qf_teams)
        finalists = self._simulate_knockout_round(sf_teams)
        champion = self._simulate_knockout_round(finalists)

        return champion[0] if champion else "Unknown", finalists, sf_teams

    def _execute_live_simulations_sync(
        self, n_simulations: int
    ) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
        """同步赛中模拟循环"""
        champion_counts: dict[str, int] = defaultdict(int)
        final_counts: dict[str, int] = defaultdict(int)
        semifinal_counts: dict[str, int] = defaultdict(int)

        for sim_idx in range(n_simulations):
            if sim_idx > 0 and sim_idx % 2000 == 0:
                logger.info(f"  赛中模拟进度: {sim_idx}/{n_simulations}")

            champion, finalists, sf_teams = self._simulate_live_full_tournament()
            champion_counts[champion] += 1
            for t in finalists:
                final_counts[t] += 1
            for t in sf_teams:
                semifinal_counts[t] += 1

        return champion_counts, final_counts, semifinal_counts

    async def run_live_simulation(self, n_simulations: int = 10000, as_of_date: str = "") -> dict:
        """运行赛中条件预测：已完赛用实际结果，未完赛用模拟
        
        as_of_date: 可选，如 '2026-06-15'，只使用该日期及之前的比赛结果
        """
        if not self._loaded:
            await self.load_data()

        # 加载赛中结果（支持日期过滤）
        all_live_results = await db.get_live_results(as_of_date=as_of_date)

        if not all_live_results:
            # 没有赛中结果，回退到普通模拟
            logger.info("[预测引擎] 无赛中结果%s，回退到普通模拟",
                        f" (截止 {as_of_date})" if as_of_date else "")
            return await self.run_simulation(n_simulations=n_simulations)

        # 临时替换 live_results 和 live_elo
        original_live_results = self.live_results
        original_live_elo = self.live_elo
        self.live_results = all_live_results
        self._update_live_elo()

        # 临时替换 elo_ratings 为 live_elo
        original_elo = self.elo_ratings
        if self.live_elo:
            self.elo_ratings = self.live_elo

        logger.info(
            f"[预测引擎] 开始赛中条件预测，共 {n_simulations} 次，"
            f"已录入 {len(self.live_results)} 场实际结果"
            f"{f' (截止 {as_of_date})' if as_of_date else ''}"
        )

        try:
            champion_counts, final_counts, semifinal_counts = (
                await asyncio.to_thread(self._execute_live_simulations_sync, n_simulations)
            )
        finally:
            # 恢复原始状态
            self.elo_ratings = original_elo
            self.live_results = original_live_results
            self.live_elo = original_live_elo

        teams_result = []
        for team, count in sorted(champion_counts.items(), key=lambda x: x[1], reverse=True):
            prob = count / n_simulations * 100
            teams_result.append({
                "team": team,
                "probability": round(prob, 2),
                "championships": count,
                "finals": final_counts.get(team, 0),
                "semifinals": semifinal_counts.get(team, 0),
            })

        # 统计赛事进度
        group_matches_completed = sum(
            1 for r in self.live_results if r.get("stage") == "Group"
        )
        total_group_matches = 72  # 12组 × 6场

        logger.info(
            f"[预测引擎] 赛中条件预测完成！"
            f"{n_simulations} 次，{len(self.live_results)} 场实际结果已纳入"
        )

        return {
            "total_simulations": n_simulations,
            "teams_count": len(teams_result),
            "top_champion": teams_result[0]["team"] if teams_result else "N/A",
            "top_probability": teams_result[0]["probability"] if teams_result else 0,
            "teams": teams_result,
            "algorithm_version": "v3.4-live",
            "features": [
                "Elo评分体系(净胜球加权+衰退机制)",
                "泊松进球模型(动态λ基于Elo差值)",
                "点球大战综合模型(Elo+状态+历史)",
                "赛中实际结果纳入(条件预测)",
                "赛中Elo实时更新(实际比赛结果增量)",
            ],
            "live_progress": {
                "completed_matches": len(self.live_results),
                "group_matches_completed": group_matches_completed,
                "total_group_matches": total_group_matches,
                "elo_updated": self.live_elo is not None,
                "as_of_date": as_of_date or "",
            },
            "cached": False,
            "cache_version": self._cache_version,
        }


# 全局预测引擎实例
engine = PredictionEngine()
