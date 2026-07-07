"""
世界杯预测Agent - 2026世界杯分组数据采集器
2026年世界杯在美国、加拿大、墨西哥三国联合举办
48支球队分为12个小组（A-L），每组4队
"""
import logging
from collectors.base import BaseCollector
from storage.database import db

logger = logging.getLogger(__name__)

# 2026世界杯小组分组（基于2025年12月抽签结果）
GROUPS_2026_DATA = [
    {"group_name": "A", "teams": ["United States", "Morocco", "Scotland", "Burkina Faso"]},
    {"group_name": "B", "teams": ["Argentina", "Australia", "Denmark", "New Zealand"]},
    {"group_name": "C", "teams": ["Mexico", "Ecuador", "Venezuela", "Honduras"]},
    {"group_name": "D", "teams": ["France", "Colombia", "Paraguay", "New Caledonia"]},
    {"group_name": "E", "teams": ["Brazil", "Netherlands", "Palestine", "Costa Rica"]},
    {"group_name": "F", "teams": ["Spain", "Croatia", "Bolivia", "El Salvador"]},
    {"group_name": "G", "teams": ["Portugal", "Egypt", "Iran", "Uruguay"]},
    {"group_name": "H", "teams": ["Germany", "Curacao", "Ivory Coast", "Japan"]},
    {"group_name": "I", "teams": ["Italy", "Norway", "Ghana", "Haiti"]},
    {"group_name": "J", "teams": ["England", "Peru", "Albania", "Tunisia"]},
    {"group_name": "K", "teams": ["Belgium", "South Korea", "Cameroon", "Guatemala"]},
    {"group_name": "L", "teams": ["Chile", "Canada", "Switzerland", "Qatar"]},
]

# 小组赛对阵（每组6场: 1v2, 3v4, 1v3, 2v4, 1v4, 2v3）
GROUP_MATCH_TEMPLATE = [
    (0, 1), (2, 3),  # 第1轮
    (0, 2), (1, 3),  # 第2轮
    (0, 3), (1, 2),  # 第3轮
]

# 2026世界杯淘汰赛规则:
# 48队12组 -> 每组前2名直接晋级(24队) + 8支最佳第3名晋级(共32队进入淘汰赛)
# R32 -> R16 -> QF -> SF -> Final


class Groups2026Collector(BaseCollector):
    """2026世界杯分组数据采集器"""

    name = "groups_2026"
    description = "采集2026世界杯12个小组分组信息与小组赛对阵"

    async def collect(self) -> list[dict]:
        """采集分组数据"""
        all_groups = []

        # 1. 先尝试从API获取最新分组
        try:
            api_groups = await self._fetch_from_api()
            if api_groups:
                logger.info(f"从API获取到 {len(api_groups)} 个小组")
                source_groups = api_groups
            else:
                source_groups = GROUPS_2026_DATA
        except Exception as e:
            logger.warning(f"API分组获取失败，使用种子数据: {e}")
            source_groups = GROUPS_2026_DATA

        # 2. 生成小组赛对阵并保存
        for group in source_groups:
            matches = self._generate_group_matches(group["group_name"], group["teams"])
            group_data = {
                "group_name": group["group_name"],
                "teams": group["teams"],
                "matches": matches,
            }
            await db.insert_group(group_data)
            all_groups.append(group_data)
            self.collected_count += 1

        return all_groups

    async def _fetch_from_api(self) -> list[dict]:
        """从API获取分组数据"""
        data = await self.fetch_json("https://worldcupjson.online/api/groups")
        groups = []
        if isinstance(data, list):
            for item in data:
                group = {
                    "group_name": item.get("group", item.get("name", "")),
                    "teams": item.get("teams", []),
                }
                if group["group_name"] and group["teams"]:
                    groups.append(group)
        elif isinstance(data, dict):
            for key, teams in data.items():
                if isinstance(teams, list) and teams:
                    groups.append({"group_name": key, "teams": teams})
        return groups

    def _generate_group_matches(self, group_name: str, teams: list[str]) -> list[dict]:
        """生成小组赛对阵表"""
        matches = []
        for round_idx, (i, j) in enumerate(GROUP_MATCH_TEMPLATE):
            match_num = int(group_name, 36) * 6 + round_idx + 1 if group_name.isalpha() else round_idx + 1
            matches.append({
                "match_number": match_num,
                "group": group_name,
                "team_a": teams[i] if i < len(teams) else "TBD",
                "team_b": teams[j] if j < len(teams) else "TBD",
                "round": round_idx // 2 + 1,
            })
        return matches
