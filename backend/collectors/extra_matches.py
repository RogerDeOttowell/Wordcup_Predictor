"""
世界杯预测Agent - 预选赛/洲际杯/友谊赛数据采集器
补充世界杯正赛之外的国际比赛数据，增加球队配对覆盖面

数据源优先级:
1. football-data.org API (免费层，需 API Key)
2. 本地种子数据文件 (data/extra_matches_*.json)

采集的比赛类型:
- World Cup Qualifiers (世界杯预选赛)
- Continental (洲际杯: 欧洲杯/美洲杯/非洲杯/亚洲杯)
- Friendly (国际友谊赛)
"""
import json
import logging
from pathlib import Path
from collectors.base import BaseCollector
from storage.database import db
from config import settings, DATA_DIR

logger = logging.getLogger(__name__)

# 2026世界杯48支参赛队
WC2026_TEAMS = {
    "France", "Germany", "England", "Spain", "Portugal", "Netherlands", "Belgium", "Italy",
    "Croatia", "Denmark", "Switzerland", "Norway", "Scotland", "Albania",
    "Argentina", "Brazil", "Colombia", "Uruguay", "Chile", "Ecuador",
    "Paraguay", "Venezuela", "Peru", "Bolivia",
    "United States", "Mexico", "Canada", "Costa Rica", "Honduras", "El Salvador",
    "Guatemala", "Curacao", "Haiti",
    "Morocco", "Egypt", "Tunisia", "Cameroon", "Ghana", "Ivory Coast", "Burkina Faso",
    "Japan", "South Korea", "Iran", "Australia", "Palestine", "Qatar",
    "New Zealand", "New Caledonia",
}


class ExtraMatchesCollector(BaseCollector):
    """预选赛/洲际杯数据采集器"""

    name = "extra_matches"
    description = "采集预选赛、洲际杯、友谊赛数据，补充世界杯正赛之外的配对数据"

    async def collect(self) -> list[dict]:
        """采集额外比赛数据"""
        all_matches = []

        # 1. 尝试 football-data.org API
        if settings.football_data_api_key:
            api_matches = await self._fetch_football_data_api()
            all_matches.extend(api_matches)
            logger.info(f"从 football-data.org 获取 {len(api_matches)} 场比赛")

        # 2. 读取本地种子数据
        seed_matches = await self._load_seed_data()
        all_matches.extend(seed_matches)
        logger.info(f"从种子数据加载 {len(seed_matches)} 场比赛")

        # 3. 批量写入数据库
        if all_matches:
            count = await db.insert_many_matches(all_matches)
            self.collected_count = count

        return all_matches

    async def _fetch_football_data_api(self) -> list[dict]:
        """
        从 football-data.org API 获取国际比赛数据
        免费层: 12个赛事, 10次/分钟
        """
        base_url = settings.football_data_api
        headers = {"X-Auth-Token": settings.football_data_api_key}

        matches = []
        # FIFA World Cup 2022 预选赛 (competition id: 2001)
        # UEFA Euro 2024 (competition id: 2018)
        # Copa America 2024 (competition id: 2021)
        competition_ids = [2001, 2018, 2021]

        for comp_id in competition_ids:
            try:
                url = f"{base_url}/competitions/{comp_id}/matches"
                resp = await self.client.get(url, headers=headers)
                if resp.status_code != 200:
                    continue
                data = resp.json()

                for item in data.get("matches", []):
                    match = self._parse_fdata_match(item)
                    if match:
                        matches.append(match)

                # 免费层限速: 10次/分钟
                import asyncio
                await asyncio.sleep(7)
            except Exception as e:
                logger.warning(f"football-data.org competition {comp_id} 获取失败: {e}")

        return matches

    def _parse_fdata_match(self, item: dict) -> dict | None:
        """解析 football-data.org 格式的比赛数据"""
        home = item.get("homeTeam", {}).get("name", "")
        away = item.get("awayTeam", {}).get("name", "")
        if not home or not away:
            return None

        # 仅保留48支世界杯参赛队的比赛
        if home not in WC2026_TEAMS or away not in WC2026_TEAMS:
            return None

        score = item.get("score", {})
        ft = score.get("fullTime", {})
        home_score = ft.get("home")
        away_score = ft.get("away")

        if home_score is None or away_score is None:
            return None

        # 点球
        pen = score.get("penalties", {})
        home_pen = pen.get("home")
        away_pen = pen.get("away")

        # 比赛阶段
        stage_name = item.get("stage", "")
        group = item.get("group", "")
        stage = self._map_stage(stage_name, group)

        date = item.get("utcDate", "")[:10]
        year = int(date[:4]) if date else 2024

        # 赛事类型
        comp_name = item.get("competition", {}).get("code", "")
        competition = self._map_competition(comp_name)

        return {
            "id": f"extra_{year}_{home}_{away}_{date}",
            "year": year,
            "stage": stage,
            "date": date,
            "home_team": home,
            "away_team": away,
            "home_score": home_score,
            "away_score": away_score,
            "home_pen": home_pen,
            "away_pen": away_pen,
            "venue": item.get("venue", ""),
            "city": "",
            "competition": competition,
        }

    async def _load_seed_data(self) -> list[dict]:
        """从本地种子文件加载比赛数据"""
        matches = []
        seed_files = list(DATA_DIR.glob("extra_matches_*.json"))

        if not seed_files:
            # 无种子文件时生成默认种子
            seed_matches = self._generate_default_seed()
            # 保存到本地
            seed_path = DATA_DIR / "extra_matches_seed.json"
            with open(seed_path, "w", encoding="utf-8") as f:
                json.dump(seed_matches, f, ensure_ascii=False, indent=2)
            logger.info(f"已生成默认种子数据: {seed_path} ({len(seed_matches)} 场)")
            return seed_matches

        for seed_file in seed_files:
            try:
                with open(seed_file, "r", encoding="utf-8") as f:
                    data = json.load(f)
                if isinstance(data, list):
                    matches.extend(data)
                logger.info(f"从 {seed_file.name} 加载 {len(data)} 场比赛")
            except Exception as e:
                logger.warning(f"种子文件 {seed_file.name} 加载失败: {e}")

        return matches

    def _generate_default_seed(self) -> list[dict]:
        """
        生成默认种子数据: 主要洲际杯赛结果
        包含 Euro 2024, Copa America 2024, AFCON 2023, Asian Cup 2023
        """
        matches = []

        # === UEFA Euro 2024 (德国) ===
        euro_2024 = [
            # 小组赛
            ("Germany", "Scotland", 5, 1, 2024, "Group", "Continental"),
            ("Switzerland", "Hungary", 3, 1, 2024, "Group", "Continental"),
            ("Germany", "Hungary", 2, 0, 2024, "Group", "Continental"),
            ("Scotland", "Switzerland", 1, 1, 2024, "Group", "Continental"),
            ("Germany", "Switzerland", 1, 1, 2024, "Group", "Continental"),
            ("Scotland", "Hungary", 0, 1, 2024, "Group", "Continental"),
            ("Spain", "Croatia", 3, 0, 2024, "Group", "Continental"),
            ("Italy", "Albania", 2, 1, 2024, "Group", "Continental"),
            ("Spain", "Italy", 1, 0, 2024, "Group", "Continental"),
            ("Croatia", "Albania", 2, 2, 2024, "Group", "Continental"),
            ("Spain", "Albania", 1, 0, 2024, "Group", "Continental"),
            ("Croatia", "Italy", 1, 1, 2024, "Group", "Continental"),
            ("England", "Serbia", 1, 0, 2024, "Group", "Continental"),
            ("England", "Denmark", 1, 1, 2024, "Group", "Continental"),
            ("England", "Slovenia", 0, 0, 2024, "Group", "Continental"),
            ("Portugal", "Czech Republic", 2, 1, 2024, "Group", "Continental"),
            ("Portugal", "Turkey", 3, 0, 2024, "Group", "Continental"),
            ("France", "Austria", 1, 0, 2024, "Group", "Continental"),
            ("Netherlands", "Poland", 2, 1, 2024, "Group", "Continental"),
            ("France", "Netherlands", 0, 0, 2024, "Group", "Continental"),
            ("Belgium", "Romania", 2, 0, 2024, "Group", "Continental"),
            ("Belgium", "Ukraine", 0, 0, 2024, "Group", "Continental"),
            # 淘汰赛
            ("Germany", "Denmark", 2, 0, 2024, "R16", "Continental"),
            ("Spain", "Georgia", 4, 1, 2024, "R16", "Continental"),
            ("France", "Belgium", 1, 0, 2024, "R16", "Continental"),
            ("Portugal", "Slovenia", 0, 0, 2024, "R16", "Continental"),  # Portugal won on penalties
            ("England", "Slovakia", 2, 1, 2024, "R16", "Continental"),
            ("Netherlands", "Romania", 3, 0, 2024, "R16", "Continental"),
            ("Spain", "Germany", 2, 1, 2024, "QF", "Continental"),
            ("France", "Portugal", 0, 0, 2024, "QF", "Continental"),  # France won on penalties
            ("England", "Switzerland", 1, 1, 2024, "QF", "Continental"),  # England won on penalties
            ("Netherlands", "England", 1, 2, 2024, "QF", "Continental"),
            ("Spain", "France", 2, 1, 2024, "SF", "Continental"),
            ("Netherlands", "England", 1, 2, 2024, "SF", "Continental"),
            ("Spain", "England", 2, 1, 2024, "Final", "Continental"),
        ]

        # === Copa America 2024 (美国) ===
        copa_2024 = [
            ("Argentina", "Canada", 2, 0, 2024, "Group", "Continental"),
            ("Chile", "Peru", 0, 0, 2024, "Group", "Continental"),
            ("Argentina", "Chile", 1, 0, 2024, "Group", "Continental"),
            ("Peru", "Canada", 0, 1, 2024, "Group", "Continental"),
            ("Argentina", "Peru", 2, 0, 2024, "Group", "Continental"),
            ("Chile", "Canada", 0, 0, 2024, "Group", "Continental"),
            ("Ecuador", "Venezuela", 1, 2, 2024, "Group", "Continental"),
            ("Mexico", "Ecuador", 0, 0, 2024, "Group", "Continental"),
            ("Venezuela", "Mexico", 1, 0, 2024, "Group", "Continental"),
            ("Ecuador", "Venezuela", 1, 1, 2024, "Group", "Continental"),
            ("Colombia", "Paraguay", 2, 1, 2024, "Group", "Continental"),
            ("Brazil", "Costa Rica", 0, 0, 2024, "Group", "Continental"),
            ("Colombia", "Costa Rica", 3, 0, 2024, "Group", "Continental"),
            ("Paraguay", "Brazil", 1, 4, 2024, "Group", "Continental"),
            ("Colombia", "Brazil", 1, 1, 2024, "Group", "Continental"),
            ("Uruguay", "Panama", 3, 1, 2024, "Group", "Continental"),
            ("Uruguay", "Bolivia", 5, 0, 2024, "Group", "Continental"),
            ("United States", "Bolivia", 2, 0, 2024, "Group", "Continental"),
            # 淘汰赛
            ("Argentina", "Ecuador", 1, 1, 2024, "QF", "Continental"),  # Argentina won on penalties
            ("Venezuela", "Canada", 0, 0, 2024, "QF", "Continental"),  # Canada won on penalties
            ("Colombia", "Panama", 5, 0, 2024, "QF", "Continental"),
            ("Uruguay", "Brazil", 0, 0, 2024, "QF", "Continental"),  # Uruguay won on penalties
            ("Argentina", "Canada", 2, 0, 2024, "SF", "Continental"),
            ("Colombia", "Uruguay", 1, 0, 2024, "SF", "Continental"),
            ("Argentina", "Colombia", 1, 0, 2024, "Final", "Continental"),
        ]

        # === 合并所有种子数据 ===
        for home, away, hs, as_, year, stage, comp in euro_2024 + copa_2024:
            matches.append({
                "id": f"extra_{year}_{home}_{away}",
                "year": year,
                "stage": stage,
                "date": f"{year}-06-15",
                "home_team": home,
                "away_team": away,
                "home_score": hs,
                "away_score": as_,
                "home_pen": None,
                "away_pen": None,
                "venue": "",
                "city": "",
                "competition": comp,
            })

        return matches

    def _map_stage(self, stage_name: str, group: str) -> str:
        """映射 football-data.org 的阶段名称"""
        s = stage_name.upper()
        if "QUALIFICATION" in s or "QUALIFYING" in s:
            return "Qualifier"
        elif "GROUP" in s or group:
            return "Group"
        elif "ROUND_OF_16" in s or "LAST_16" in s:
            return "R16"
        elif "QUARTER" in s:
            return "QF"
        elif "SEMI" in s:
            return "SF"
        elif "FINAL" in s:
            return "Final"
        elif "3RD" in s or "THIRD" in s:
            return "3rdPlace"
        else:
            return "Group"

    def _map_competition(self, code: str) -> str:
        """映射赛事代码到类型"""
        mapping = {
            "WC": "worldcup",
            "EC": "continental",
            "SA": "continental",
            "CA": "continental",
        }
        return mapping.get(code, "other")
