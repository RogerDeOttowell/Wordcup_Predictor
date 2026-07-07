"""
世界杯预测Agent - 球队数据采集器
数据来源: worldcupjson.online API + 内置种子数据
"""
import logging
from collectors.base import BaseCollector
from storage.database import db

logger = logging.getLogger(__name__)

# 2026世界杯48支参赛球队种子数据
SEED_TEAMS = [
    # Group A
    {"name": "United States", "name_cn": "美国", "fifa_code": "USA", "confederation": "CONCACAF", "group": "A"},
    {"name": "Morocco", "name_cn": "摩洛哥", "fifa_code": "MAR", "confederation": "CAF", "group": "A"},
    {"name": "Scotland", "name_cn": "苏格兰", "fifa_code": "SCO", "confederation": "UEFA", "group": "A"},
    {"name": "Burkina Faso", "name_cn": "布基纳法索", "fifa_code": "BFA", "confederation": "CAF", "group": "A"},
    # Group B
    {"name": "Argentina", "name_cn": "阿根廷", "fifa_code": "ARG", "confederation": "CONMEBOL", "group": "B",
     "world_cup_titles": 3, "world_cup_appearances": 18, "best_result": "Champion (1978,1986,2022)"},
    {"name": "Australia", "name_cn": "澳大利亚", "fifa_code": "AUS", "confederation": "AFC", "group": "B"},
    {"name": "Denmark", "name_cn": "丹麦", "fifa_code": "DEN", "confederation": "UEFA", "group": "B"},
    {"name": "New Zealand", "name_cn": "新西兰", "fifa_code": "NZL", "confederation": "OFC", "group": "B"},
    # Group C
    {"name": "Mexico", "name_cn": "墨西哥", "fifa_code": "MEX", "confederation": "CONCACAF", "group": "C"},
    {"name": "Ecuador", "name_cn": "厄瓜多尔", "fifa_code": "ECU", "confederation": "CONMEBOL", "group": "C"},
    {"name": "Venezuela", "name_cn": "委内瑞拉", "fifa_code": "VEN", "confederation": "CONMEBOL", "group": "C"},
    {"name": "Honduras", "name_cn": "洪都拉斯", "fifa_code": "HON", "confederation": "CONCACAF", "group": "C"},
    # Group D
    {"name": "France", "name_cn": "法国", "fifa_code": "FRA", "confederation": "UEFA", "group": "D",
     "world_cup_titles": 2, "world_cup_appearances": 16, "best_result": "Champion (1998,2018)"},
    {"name": "Colombia", "name_cn": "哥伦比亚", "fifa_code": "COL", "confederation": "CONMEBOL", "group": "D"},
    {"name": "Paraguay", "name_cn": "巴拉圭", "fifa_code": "PAR", "confederation": "CONMEBOL", "group": "D"},
    {"name": "New Caledonia", "name_cn": "新喀里多尼亚", "fifa_code": "NCL", "confederation": "OFC", "group": "D"},
    # Group E
    {"name": "Brazil", "name_cn": "巴西", "fifa_code": "BRA", "confederation": "CONMEBOL", "group": "E",
     "world_cup_titles": 5, "world_cup_appearances": 22, "best_result": "Champion (1958,1962,1970,1994,2002)"},
    {"name": "Netherlands", "name_cn": "荷兰", "fifa_code": "NED", "confederation": "UEFA", "group": "E"},
    {"name": "Palestine", "name_cn": "巴勒斯坦", "fifa_code": "PLE", "confederation": "AFC", "group": "E"},
    {"name": "Costa Rica", "name_cn": "哥斯达黎加", "fifa_code": "CRC", "confederation": "CONCACAF", "group": "E"},
    # Group F
    {"name": "Spain", "name_cn": "西班牙", "fifa_code": "ESP", "confederation": "UEFA", "group": "F",
     "world_cup_titles": 1, "world_cup_appearances": 16, "best_result": "Champion (2010)"},
    {"name": "Croatia", "name_cn": "克罗地亚", "fifa_code": "CRO", "confederation": "UEFA", "group": "F"},
    {"name": "Bolivia", "name_cn": "玻利维亚", "fifa_code": "BOL", "confederation": "CONMEBOL", "group": "F"},
    {"name": "El Salvador", "name_cn": "萨尔瓦多", "fifa_code": "SLV", "confederation": "CONCACAF", "group": "F"},
    # Group G
    {"name": "Portugal", "name_cn": "葡萄牙", "fifa_code": "POR", "confederation": "UEFA", "group": "G"},
    {"name": "Egypt", "name_cn": "埃及", "fifa_code": "EGY", "confederation": "CAF", "group": "G"},
    {"name": "Iran", "name_cn": "伊朗", "fifa_code": "IRN", "confederation": "AFC", "group": "G"},
    {"name": "Uruguay", "name_cn": "乌拉圭", "fifa_code": "URU", "confederation": "CONMEBOL", "group": "G",
     "world_cup_titles": 2, "best_result": "Champion (1930,1950)"},
    # Group H
    {"name": "Germany", "name_cn": "德国", "fifa_code": "GER", "confederation": "UEFA", "group": "H",
     "world_cup_titles": 4, "world_cup_appearances": 20, "best_result": "Champion (1954,1974,1990,2014)"},
    {"name": "Curacao", "name_cn": "库拉索", "fifa_code": "CUW", "confederation": "CONCACAF", "group": "H"},
    {"name": "Ivory Coast", "name_cn": "科特迪瓦", "fifa_code": "CIV", "confederation": "CAF", "group": "H"},
    {"name": "Japan", "name_cn": "日本", "fifa_code": "JPN", "confederation": "AFC", "group": "H"},
    # Group I
    {"name": "Italy", "name_cn": "意大利", "fifa_code": "ITA", "confederation": "UEFA", "group": "I",
     "world_cup_titles": 4, "world_cup_appearances": 18, "best_result": "Champion (1934,1938,1982,2006)"},
    {"name": "Norway", "name_cn": "挪威", "fifa_code": "NOR", "confederation": "UEFA", "group": "I"},
    {"name": "Ghana", "name_cn": "加纳", "fifa_code": "GHA", "confederation": "CAF", "group": "I"},
    {"name": "Haiti", "name_cn": "海地", "fifa_code": "HAI", "confederation": "CONCACAF", "group": "I"},
    # Group J
    {"name": "England", "name_cn": "英格兰", "fifa_code": "ENG", "confederation": "UEFA", "group": "J",
     "world_cup_titles": 1, "world_cup_appearances": 16, "best_result": "Champion (1966)"},
    {"name": "Peru", "name_cn": "秘鲁", "fifa_code": "PER", "confederation": "CONMEBOL", "group": "J"},
    {"name": "Albania", "name_cn": "阿尔巴尼亚", "fifa_code": "ALB", "confederation": "UEFA", "group": "J"},
    {"name": "Tunisia", "name_cn": "突尼斯", "fifa_code": "TUN", "confederation": "CAF", "group": "J"},
    # Group K
    {"name": "Belgium", "name_cn": "比利时", "fifa_code": "BEL", "confederation": "UEFA", "group": "K"},
    {"name": "South Korea", "name_cn": "韩国", "fifa_code": "KOR", "confederation": "AFC", "group": "K"},
    {"name": "Cameroon", "name_cn": "喀麦隆", "fifa_code": "CMR", "confederation": "CAF", "group": "K"},
    {"name": "Guatemala", "name_cn": "危地马拉", "fifa_code": "GUA", "confederation": "CONCACAF", "group": "K"},
    # Group L
    {"name": "Chile", "name_cn": "智利", "fifa_code": "CHI", "confederation": "CONMEBOL", "group": "L"},
    {"name": "Canada", "name_cn": "加拿大", "fifa_code": "CAN", "confederation": "CONCACAF", "group": "L"},
    {"name": "Switzerland", "name_cn": "瑞士", "fifa_code": "SUI", "confederation": "UEFA", "group": "L"},
    {"name": "Qatar", "name_cn": "卡塔尔", "fifa_code": "QAT", "confederation": "AFC", "group": "L"},
]

# 历届世界杯冠军映射（用于补充历史数据）
WORLD_CUP_CHAMPIONS = {
    1930: "Uruguay", 1934: "Italy", 1938: "Italy", 1950: "Uruguay",
    1954: "Germany", 1958: "Brazil", 1962: "Brazil", 1966: "England",
    1970: "Brazil", 1974: "Germany", 1978: "Argentina", 1982: "Italy",
    1986: "Argentina", 1990: "Germany", 1994: "Brazil", 1998: "France",
    2002: "Brazil", 2006: "Italy", 2010: "Spain", 2014: "Germany",
    2018: "France", 2022: "Argentina",
}


class TeamCollector(BaseCollector):
    """球队数据采集器"""

    name = "teams"
    description = "采集2026世界杯48支参赛球队信息、FIFA排名和历史战绩"

    async def collect(self) -> list[dict]:
        """采集球队数据: 优先API，失败则使用种子数据"""
        teams_data = []

        # 1. 尝试从 worldcupjson.online 获取最新数据
        try:
            api_teams = await self._fetch_from_api()
            if api_teams:
                teams_data = api_teams
                logger.info(f"从API获取到 {len(api_teams)} 支球队数据")
        except Exception as e:
            logger.warning(f"API获取失败，使用种子数据: {e}")

        # 2. 如果没有API数据，使用种子数据
        if not teams_data:
            teams_data = SEED_TEAMS.copy()
            logger.info(f"使用种子数据: {len(teams_data)} 支球队")

        # 3. 尝试获取FIFA排名
        try:
            rankings = await self._fetch_fifa_rankings()
            teams_data = self._merge_rankings(teams_data, rankings)
        except Exception as e:
            logger.warning(f"FIFA排名获取失败: {e}")

        # 4. 批量存入数据库
        self.collected_count = await db.insert_many_teams(teams_data)
        logger.info(f"批量写入 {self.collected_count} 支球队")

        return teams_data

    async def _fetch_from_api(self) -> list[dict]:
        """从 worldcupjson.online API 获取球队数据"""
        data = await self.fetch_json("https://worldcupjson.online/api/teams")
        teams = []
        if isinstance(data, list):
            for item in data:
                team = {
                    "name": item.get("name", item.get("team", "")),
                    "name_cn": item.get("name_cn", ""),
                    "fifa_code": item.get("fifa_code", item.get("code", "")),
                    "confederation": item.get("confederation", item.get("confed", "")),
                    "group": item.get("group", ""),
                    "fifa_ranking": item.get("fifa_ranking", item.get("ranking")),
                }
                # 合并种子数据中的历史信息
                for seed in SEED_TEAMS:
                    if seed["name"].lower() == team["name"].lower():
                        team.update({k: v for k, v in seed.items() if k not in team or not team[k]})
                        break
                teams.append(team)
        return teams

    async def _fetch_fifa_rankings(self) -> dict:
        """从公开API获取FIFA排名"""
        try:
            data = await self.fetch_json("https://worldcupjson.online/api/ranking")
            rankings = {}
            if isinstance(data, list):
                for item in data:
                    name = item.get("team", item.get("name", ""))
                    rank = item.get("rank", item.get("ranking"))
                    if name and rank:
                        rankings[name.lower()] = rank
            return rankings
        except Exception:
            return {}

    def _merge_rankings(self, teams: list[dict], rankings: dict) -> list[dict]:
        """合并FIFA排名到球队数据"""
        for team in teams:
            name_lower = team["name"].lower()
            if name_lower in rankings and not team.get("fifa_ranking"):
                team["fifa_ranking"] = rankings[name_lower]
        return teams
