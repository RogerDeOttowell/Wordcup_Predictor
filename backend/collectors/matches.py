"""
世界杯预测Agent - 历史比赛数据采集器
主数据源: openfootball/worldcup.json (GitHub, 免费公共领域)
URL格式: https://raw.githubusercontent.com/openfootball/worldcup.json/master/{year}/worldcup.json

数据格式:
{
  "name": "World Cup 2022",
  "matches": [
    {
      "round": "Matchday 1" / "Round of 16" / "Quarter-finals" / "Semi-finals" / "Third place" / "Final",
      "date": "2022-11-20",
      "time": "19:00",
      "team1": "Qatar",
      "team2": "Ecuador",
      "score": {"ft": [0, 2], "ht": [0, 2], "p": [4, 2], "et": [3, 3]},
      "goals1": [{"name": "...", "minute": 16, "penalty": true}],
      "goals2": [...],
      "group": "Group A",
      "ground": "Al Bayt Stadium, Al Khor"
    }
  ]
}
"""
import json
import logging
from pathlib import Path
from collectors.base import BaseCollector
from storage.database import db
from config import settings, DATA_DIR

logger = logging.getLogger(__name__)

# 历届世界杯届次信息（openfootball 不提供此信息，保留种子数据）
SEED_EDITIONS = [
    {"year": 1930, "host": "Uruguay", "champion": "Uruguay", "runner_up": "Argentina", "third": "United States", "fourth": "Yugoslavia", "matches_played": 18, "goals_scored": 70},
    {"year": 1934, "host": "Italy", "champion": "Italy", "runner_up": "Czechoslovakia", "third": "Germany", "fourth": "Austria", "matches_played": 17, "goals_scored": 70},
    {"year": 1938, "host": "France", "champion": "Italy", "runner_up": "Hungary", "third": "Brazil", "fourth": "Sweden", "matches_played": 18, "goals_scored": 84},
    {"year": 1950, "host": "Brazil", "champion": "Uruguay", "runner_up": "Brazil", "third": "Sweden", "fourth": "Spain", "matches_played": 22, "goals_scored": 88},
    {"year": 1954, "host": "Switzerland", "champion": "Germany", "runner_up": "Hungary", "third": "Austria", "fourth": "Uruguay", "matches_played": 26, "goals_scored": 140},
    {"year": 1958, "host": "Sweden", "champion": "Brazil", "runner_up": "Sweden", "third": "France", "fourth": "Germany", "matches_played": 35, "goals_scored": 126},
    {"year": 1962, "host": "Chile", "champion": "Brazil", "runner_up": "Czechoslovakia", "third": "Chile", "fourth": "Yugoslavia", "matches_played": 32, "goals_scored": 89},
    {"year": 1966, "host": "England", "champion": "England", "runner_up": "Germany", "third": "Portugal", "fourth": "Soviet Union", "matches_played": 32, "goals_scored": 89},
    {"year": 1970, "host": "Mexico", "champion": "Brazil", "runner_up": "Italy", "third": "Germany", "fourth": "Uruguay", "matches_played": 32, "goals_scored": 95},
    {"year": 1974, "host": "Germany", "champion": "Germany", "runner_up": "Netherlands", "third": "Poland", "fourth": "Brazil", "matches_played": 38, "goals_scored": 97},
    {"year": 1978, "host": "Argentina", "champion": "Argentina", "runner_up": "Netherlands", "third": "Brazil", "fourth": "Italy", "matches_played": 38, "goals_scored": 102},
    {"year": 1982, "host": "Spain", "champion": "Italy", "runner_up": "Germany", "third": "Poland", "fourth": "France", "matches_played": 52, "goals_scored": 146},
    {"year": 1986, "host": "Mexico", "champion": "Argentina", "runner_up": "Germany", "third": "France", "fourth": "Belgium", "matches_played": 52, "goals_scored": 132},
    {"year": 1990, "host": "Italy", "champion": "Germany", "runner_up": "Argentina", "third": "Italy", "fourth": "England", "matches_played": 52, "goals_scored": 115},
    {"year": 1994, "host": "United States", "champion": "Brazil", "runner_up": "Italy", "third": "Sweden", "fourth": "Bulgaria", "matches_played": 52, "goals_scored": 141},
    {"year": 1998, "host": "France", "champion": "France", "runner_up": "Brazil", "third": "Croatia", "fourth": "Netherlands", "matches_played": 64, "goals_scored": 171},
    {"year": 2002, "host": "South Korea/Japan", "champion": "Brazil", "runner_up": "Germany", "third": "Turkey", "fourth": "South Korea", "matches_played": 64, "goals_scored": 161},
    {"year": 2006, "host": "Germany", "champion": "Italy", "runner_up": "France", "third": "Germany", "fourth": "Portugal", "matches_played": 64, "goals_scored": 147},
    {"year": 2010, "host": "South Africa", "champion": "Spain", "runner_up": "Netherlands", "third": "Germany", "fourth": "Uruguay", "matches_played": 64, "goals_scored": 145},
    {"year": 2014, "host": "Brazil", "champion": "Germany", "runner_up": "Argentina", "third": "Netherlands", "fourth": "Brazil", "matches_played": 64, "goals_scored": 171},
    {"year": 2018, "host": "Russia", "champion": "France", "runner_up": "Croatia", "third": "Belgium", "fourth": "England", "matches_played": 64, "goals_scored": 169},
    {"year": 2022, "host": "Qatar", "champion": "Argentina", "runner_up": "France", "third": "Croatia", "fourth": "Morocco", "matches_played": 64, "goals_scored": 172},
]

# 按优先级尝试采集的年份（从最近到最早）
FETCH_YEARS = [2022, 2018, 2014, 2010, 2006, 2026]


class MatchCollector(BaseCollector):
    """历史比赛数据采集器 - 基于 openfootball/worldcup.json"""

    name = "matches"
    description = "采集历届世界杯比赛结果（数据源: openfootball/worldcup.json）"

    async def collect(self) -> list[dict]:
        """采集历史比赛数据"""
        all_matches = []

        # 1. 批量保存届次元数据
        await db.insert_many_editions(SEED_EDITIONS)
        logger.info(f"批量写入 {len(SEED_EDITIONS)} 条届次信息")

        # 2. 逐届从 openfootball 获取比赛数据
        for year in FETCH_YEARS:
            try:
                matches = await self._fetch_openfootball(year)
                if matches:
                    # 批量写入
                    count = await db.insert_many_matches(matches)
                    all_matches.extend(matches)
                    self.collected_count += count
                    logger.info(f"{year}年世界杯: 从openfootball批量获取 {count} 场比赛")
                else:
                    logger.info(f"{year}年世界杯: openfootball无数据")
            except Exception as e:
                logger.warning(f"{year}年世界杯获取失败: {e}")

        return all_matches

    async def _fetch_openfootball(self, year: int) -> list[dict]:
        """
        获取某届世界杯数据
        策略: 1) 先读本地JSON文件  2) 本地无文件则从网络获取
        """
        # 1. 尝试本地文件
        local_file = DATA_DIR / f"worldcup_{year}.json"
        if local_file.exists():
            logger.info(f"{year}年世界杯: 从本地文件加载")
            with open(local_file, "r", encoding="utf-8") as f:
                data = json.load(f)
        else:
            # 2. 从网络获取
            url = f"{settings.openfootball_base}/{year}/worldcup.json"
            data = await self.fetch_json(url)
            # 保存到本地以供下次使用
            if isinstance(data, dict) and "matches" in data:
                with open(local_file, "w", encoding="utf-8") as f:
                    json.dump(data, f, ensure_ascii=False, indent=2)
                logger.info(f"{year}年世界杯: 数据已缓存到本地")

        if not isinstance(data, dict) or "matches" not in data:
            return []

        matches = []
        for item in data["matches"]:
            match = self._parse_openfootball_match(item, year)
            if match:
                matches.append(match)

        return matches

    def _parse_openfootball_match(self, item: dict, year: int) -> dict | None:
        """
        解析 openfootball 格式的单条比赛记录

        关键字段映射:
        - team1/team2 -> home_team/away_team
        - score.ft -> 全场比分
        - score.p  -> 点球比分
        - round    -> 判断比赛阶段
        - group    -> 小组信息
        - ground   -> 场馆
        """
        team1 = item.get("team1", "")
        team2 = item.get("team2", "")
        if not team1 or not team2:
            return None

        # 跳过尚未进行的比赛（team1/team2 为占位符如 "W101"）
        if team1.startswith("W") and team1[1:].isdigit():
            return None
        if team2.startswith("W") and team2[1:].isdigit():
            return None

        # 解析比分
        score = item.get("score", {})
        home_score = None
        away_score = None
        home_pen = None
        away_pen = None

        if isinstance(score, dict):
            ft = score.get("ft")  # 全场比分 [home, away]
            et = score.get("et")  # 加时比分 [home, away]
            p = score.get("p")    # 点球比分 [home, away]

            # 优先使用加时比分（如果有的话），否则用全场
            if et:
                home_score = et[0]
                away_score = et[1]
            elif ft:
                home_score = ft[0]
                away_score = ft[1]

            # 点球
            if p:
                home_pen = p[0]
                away_pen = p[1]

        # 解析比赛阶段
        round_str = item.get("round", "")
        group = item.get("group", "")
        stage = self._parse_stage(round_str, group)

        # 解析场馆（格式: "Stadium Name, City" 或 "City"）
        ground = item.get("ground", "")
        venue = ""
        city = ""
        if ground:
            parts = ground.split(", ")
            if len(parts) >= 2:
                venue = parts[0]
                city = ", ".join(parts[1:])
            else:
                venue = ground

        return {
            "id": f"{year}_{team1}_{team2}_{item.get('date', '')}",
            "year": year,
            "stage": stage,
            "date": item.get("date", ""),
            "home_team": team1,
            "away_team": team2,
            "home_score": home_score,
            "away_score": away_score,
            "home_pen": home_pen,
            "away_pen": away_pen,
            "venue": venue,
            "city": city,
        }

    def _parse_stage(self, round_str: str, group: str) -> str:
        """
        从 round 字段解析比赛阶段

        openfootball 的 round 格式:
        - "Matchday N"       -> Group (小组赛)
        - "Round of 16"      -> R16 (1/8决赛)
        - "Quarter-finals"   -> QF (1/4决赛)
        - "Semi-finals"      -> SF (半决赛)
        - "Third place"      -> 3rdPlace (三四名)
        - "Final"            -> Final (决赛)
        """
        r = round_str.lower().strip()

        if r.startswith("matchday") or group:
            return "Group"
        elif "16" in r or "round of 16" in r:
            return "R16"
        elif "quarter" in r:
            return "QF"
        elif "semi" in r:
            return "SF"
        elif "third" in r or "3rd" in r:
            return "3rdPlace"
        elif r == "final":
            return "Final"
        else:
            # 未知轮次默认小组赛
            return "Group"
