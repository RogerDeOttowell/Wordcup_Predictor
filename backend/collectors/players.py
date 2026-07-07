"""
世界杯预测Agent - 球员数据采集器
数据来源: 内置种子数据（核心球员）+ API扩展
"""
import logging
from collectors.base import BaseCollector
from storage.database import db

logger = logging.getLogger(__name__)

# 2026世界杯各队核心球员种子数据
SEED_PLAYERS = {
    "Argentina": [
        {"name": "Lionel Messi", "name_cn": "梅西", "position": "FW", "club": "Inter Miami", "age": 39, "caps": 190, "goals": 112},
        {"name": "Emiliano Martinez", "name_cn": "马丁内斯", "position": "GK", "club": "Aston Villa", "age": 34, "caps": 40, "goals": 0},
        {"name": "Julian Alvarez", "name_cn": "阿尔瓦雷斯", "position": "FW", "club": "Atletico Madrid", "age": 26, "caps": 35, "goals": 12},
        {"name": "Enzo Fernandez", "name_cn": "恩佐·费尔南德斯", "position": "MF", "club": "Chelsea", "age": 25, "caps": 25, "goals": 4},
        {"name": "Alexis Mac Allister", "name_cn": "麦卡利斯特", "position": "MF", "club": "Liverpool", "age": 27, "caps": 30, "goals": 3},
    ],
    "France": [
        {"name": "Kylian Mbappe", "name_cn": "姆巴佩", "position": "FW", "club": "Real Madrid", "age": 27, "caps": 90, "goals": 50},
        {"name": "Antoine Griezmann", "name_cn": "格列兹曼", "position": "MF", "club": "Atletico Madrid", "age": 35, "caps": 135, "goals": 45},
        {"name": "Ousmane Dembele", "name_cn": "登贝莱", "position": "FW", "club": "PSG", "age": 29, "caps": 70, "goals": 8},
        {"name": "Aurelien Tchouameni", "name_cn": "楚阿梅尼", "position": "MF", "club": "Real Madrid", "age": 26, "caps": 35, "goals": 3},
        {"name": "William Saliba", "name_cn": "萨利巴", "position": "DF", "club": "Arsenal", "age": 25, "caps": 25, "goals": 2},
    ],
    "Brazil": [
        {"name": "Vinicius Junior", "name_cn": "维尼修斯", "position": "FW", "club": "Real Madrid", "age": 26, "caps": 35, "goals": 7},
        {"name": "Rodrygo", "name_cn": "罗德里戈", "position": "FW", "club": "Real Madrid", "age": 25, "caps": 28, "goals": 6},
        {"name": "Alisson", "name_cn": "阿利松", "position": "GK", "club": "Liverpool", "age": 33, "caps": 65, "goals": 0},
        {"name": "Bruno Guimaraes", "name_cn": "布鲁诺·吉马良斯", "position": "MF", "club": "Newcastle", "age": 28, "caps": 22, "goals": 2},
        {"name": "Marquinhos", "name_cn": "马尔基尼奥斯", "position": "DF", "club": "PSG", "age": 32, "caps": 80, "goals": 3},
    ],
    "England": [
        {"name": "Harry Kane", "name_cn": "凯恩", "position": "FW", "club": "Bayern Munich", "age": 33, "caps": 105, "goals": 72},
        {"name": "Jude Bellingham", "name_cn": "贝林厄姆", "position": "MF", "club": "Real Madrid", "age": 23, "caps": 40, "goals": 6},
        {"name": "Bukayo Saka", "name_cn": "萨卡", "position": "FW", "club": "Arsenal", "age": 25, "caps": 45, "goals": 14},
        {"name": "Declan Rice", "name_cn": "赖斯", "position": "MF", "club": "Arsenal", "age": 27, "caps": 55, "goals": 4},
        {"name": "Jordan Pickford", "name_cn": "皮克福德", "position": "GK", "club": "Everton", "age": 32, "caps": 65, "goals": 0},
    ],
    "Germany": [
        {"name": "Jamal Musiala", "name_cn": "穆西亚拉", "position": "MF", "club": "Bayern Munich", "age": 23, "caps": 35, "goals": 6},
        {"name": "Florian Wirtz", "name_cn": "维尔茨", "position": "MF", "club": "Bayer Leverkusen", "age": 23, "caps": 25, "goals": 5},
        {"name": "Kai Havertz", "name_cn": "哈弗茨", "position": "FW", "club": "Arsenal", "age": 27, "caps": 50, "goals": 14},
        {"name": "Joshua Kimmich", "name_cn": "基米希", "position": "MF", "club": "Bayern Munich", "age": 31, "caps": 95, "goals": 6},
        {"name": "Antonio Rudiger", "name_cn": "吕迪格", "position": "DF", "club": "Real Madrid", "age": 33, "caps": 70, "goals": 3},
    ],
    "Spain": [
        {"name": "Lamine Yamal", "name_cn": "亚马尔", "position": "FW", "club": "Barcelona", "age": 19, "caps": 15, "goals": 4},
        {"name": "Pedri", "name_cn": "佩德里", "position": "MF", "club": "Barcelona", "age": 23, "caps": 30, "goals": 2},
        {"name": "Rodri", "name_cn": "罗德里", "position": "MF", "club": "Manchester City", "age": 30, "caps": 55, "goals": 3},
        {"name": "Dani Olmo", "name_cn": "奥尔莫", "position": "MF", "club": "Barcelona", "age": 28, "caps": 30, "goals": 8},
        {"name": "Unai Simon", "name_cn": "西蒙", "position": "GK", "club": "Athletic Bilbao", "age": 29, "caps": 40, "goals": 0},
    ],
    "Portugal": [
        {"name": "Cristiano Ronaldo", "name_cn": "C罗", "position": "FW", "club": "Al-Nassr", "age": 41, "caps": 220, "goals": 138},
        {"name": "Bruno Fernandes", "name_cn": "布鲁诺·费尔南德斯", "position": "MF", "club": "Manchester United", "age": 31, "caps": 75, "goals": 22},
        {"name": "Bernardo Silva", "name_cn": "贝尔纳多·席尔瓦", "position": "MF", "club": "Manchester City", "age": 31, "caps": 95, "goals": 12},
        {"name": "Rafael Leao", "name_cn": "莱奥", "position": "FW", "club": "AC Milan", "age": 27, "caps": 35, "goals": 6},
        {"name": "Ruben Dias", "name_cn": "迪亚斯", "position": "DF", "club": "Manchester City", "age": 29, "caps": 60, "goals": 3},
    ],
    "Netherlands": [
        {"name": "Virgil van Dijk", "name_cn": "范迪克", "position": "DF", "club": "Liverpool", "age": 35, "caps": 80, "goals": 7},
        {"name": "Cody Gakpo", "name_cn": "加克波", "position": "FW", "club": "Liverpool", "age": 27, "caps": 35, "goals": 14},
        {"name": "Frenkie de Jong", "name_cn": "德容", "position": "MF", "club": "Barcelona", "age": 29, "caps": 55, "goals": 2},
        {"name": "Xavi Simons", "name_cn": "哈维·西蒙斯", "position": "MF", "club": "RB Leipzig", "age": 23, "caps": 20, "goals": 4},
    ],
    "Belgium": [
        {"name": "Kevin De Bruyne", "name_cn": "德布劳内", "position": "MF", "club": "Manchester City", "age": 35, "caps": 105, "goals": 28},
        {"name": "Romelu Lukaku", "name_cn": "卢卡库", "position": "FW", "club": "Napoli", "age": 33, "caps": 115, "goals": 85},
        {"name": "Jeremy Doku", "name_cn": "多库", "position": "FW", "club": "Manchester City", "age": 24, "caps": 25, "goals": 4},
    ],
    "Italy": [
        {"name": "Gianluigi Donnarumma", "name_cn": "多纳鲁马", "position": "GK", "club": "PSG", "age": 27, "caps": 65, "goals": 0},
        {"name": "Nicolò Barella", "name_cn": "巴雷拉", "position": "MF", "club": "Inter Milan", "age": 29, "caps": 55, "goals": 9},
        {"name": "Federico Chiesa", "name_cn": "基耶萨", "position": "FW", "club": "Liverpool", "age": 28, "caps": 50, "goals": 8},
    ],
    "Croatia": [
        {"name": "Luka Modric", "name_cn": "莫德里奇", "position": "MF", "club": "Real Madrid", "age": 41, "caps": 180, "goals": 27},
        {"name": "Mateo Kovacic", "name_cn": "科瓦契奇", "position": "MF", "club": "Manchester City", "age": 32, "caps": 100, "goals": 5},
        {"name": "Josko Gvardiol", "name_cn": "格瓦迪奥尔", "position": "DF", "club": "Manchester City", "age": 24, "caps": 35, "goals": 3},
    ],
    "United States": [
        {"name": "Christian Pulisic", "name_cn": "普利西奇", "position": "FW", "club": "AC Milan", "age": 28, "caps": 75, "goals": 28},
        {"name": "Weston McKennie", "name_cn": "麦肯尼", "position": "MF", "club": "Juventus", "age": 28, "caps": 55, "goals": 11},
        {"name": "Tim Weah", "name_cn": "蒂姆·维阿", "position": "FW", "club": "Juventus", "age": 26, "caps": 35, "goals": 6},
    ],
    "Mexico": [
        {"name": "Hirving Lozano", "name_cn": "洛萨诺", "position": "FW", "club": "PSV", "age": 31, "caps": 70, "goals": 20},
        {"name": "Edson Alvarez", "name_cn": "阿尔瓦雷斯", "position": "MF", "club": "West Ham", "age": 29, "caps": 75, "goals": 5},
    ],
    "Japan": [
        {"name": "Kaoru Mitoma", "name_cn": "三笘薫", "position": "FW", "club": "Brighton", "age": 29, "caps": 25, "goals": 9},
        {"name": "Takefusa Kubo", "name_cn": "久保建英", "position": "MF", "club": "Real Sociedad", "age": 25, "caps": 35, "goals": 5},
        {"name": "Wataru Endo", "name_cn": "远藤航", "position": "MF", "club": "Liverpool", "age": 33, "caps": 55, "goals": 3},
    ],
    "South Korea": [
        {"name": "Son Heung-min", "name_cn": "孙兴慜", "position": "FW", "club": "Tottenham", "age": 34, "caps": 130, "goals": 48},
        {"name": "Kim Min-jae", "name_cn": "金玟哉", "position": "DF", "club": "Bayern Munich", "age": 29, "caps": 55, "goals": 4},
        {"name": "Lee Kang-in", "name_cn": "李刚仁", "position": "MF", "club": "PSG", "age": 25, "caps": 25, "goals": 5},
    ],
    "Morocco": [
        {"name": "Achraf Hakimi", "name_cn": "阿什拉夫", "position": "DF", "club": "PSG", "age": 28, "caps": 75, "goals": 10},
        {"name": "Youssef En-Nesyri", "name_cn": "恩内斯里", "position": "FW", "club": "Fenerbahce", "age": 29, "caps": 65, "goals": 20},
    ],
    "Uruguay": [
        {"name": "Federico Valverde", "name_cn": "巴尔韦德", "position": "MF", "club": "Real Madrid", "age": 28, "caps": 60, "goals": 6},
        {"name": "Darwin Nunez", "name_cn": "努涅斯", "position": "FW", "club": "Liverpool", "age": 27, "caps": 30, "goals": 12},
    ],
    "Colombia": [
        {"name": "Luis Diaz", "name_cn": "路易斯·迪亚斯", "position": "FW", "club": "Liverpool", "age": 29, "caps": 50, "goals": 12},
        {"name": "James Rodriguez", "name_cn": "J罗", "position": "MF", "club": "Rayo Vallecano", "age": 35, "caps": 110, "goals": 28},
    ],
}


class PlayerCollector(BaseCollector):
    """球员数据采集器"""

    name = "players"
    description = "采集2026世界杯各国家队核心球员信息"

    async def collect(self) -> list[dict]:
        """采集球员数据"""
        all_players = []

        # 1. 使用种子数据
        for team_name, players in SEED_PLAYERS.items():
            for player in players:
                player["team"] = team_name
                all_players.append(player)

        logger.info(f"种子球员数据: {len(all_players)} 人")

        # 2. 尝试从API获取更多球员信息
        try:
            api_players = await self._fetch_from_api()
            existing_names = {p["name"] for p in all_players}
            for player in api_players:
                if player["name"] not in existing_names:
                    all_players.append(player)
                    existing_names.add(player["name"])
        except Exception as e:
            logger.warning(f"API球员数据获取失败: {e}")

        # 3. 批量写入数据库
        self.collected_count = await db.insert_many_players(all_players)
        logger.info(f"批量写入 {self.collected_count} 名球员")

        return all_players

    async def _fetch_from_api(self) -> list[dict]:
        """尝试从API获取球员数据"""
        # 预留API扩展接口
        return []
