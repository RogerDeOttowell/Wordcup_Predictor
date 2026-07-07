"""
数据采集器模块
统一管理所有采集器
"""
from collectors.base import BaseCollector
from collectors.teams import TeamCollector
from collectors.matches import MatchCollector
from collectors.players import PlayerCollector
from collectors.groups_2026 import Groups2026Collector
from collectors.extra_matches import ExtraMatchesCollector

# 所有可用采集器注册表
ALL_COLLECTORS: dict[str, type[BaseCollector]] = {
    "teams": TeamCollector,
    "matches": MatchCollector,
    "players": PlayerCollector,
    "groups_2026": Groups2026Collector,
    "extra_matches": ExtraMatchesCollector,
}


async def run_collector(name: str) -> dict:
    """运行指定采集器"""
    if name not in ALL_COLLECTORS:
        return {"success": False, "error": f"未知采集器: {name}"}
    collector = ALL_COLLECTORS[name]()
    try:
        result = await collector.run()
        return result
    finally:
        await collector.close()


async def run_all_collectors() -> list[dict]:
    """按顺序运行所有采集器"""
    results = []
    order = ["teams", "groups_2026", "matches", "extra_matches", "players"]
    for name in order:
        result = await run_collector(name)
        results.append(result)
    return results
