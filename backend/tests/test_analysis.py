"""
数据分析端点测试: /analysis/*
"""
import pytest


@pytest.mark.asyncio
async def test_team_stats_all_years(client):
    """获取所有年份的球队胜率统计"""
    resp = await client.get("/analysis/team-stats")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert isinstance(data["data"], list)
    assert len(data["data"]) > 0
    # 验证返回结构
    first = data["data"][0]
    assert "team" in first
    assert "played" in first
    assert "win_rate" in first


@pytest.mark.asyncio
async def test_team_stats_by_year(client):
    """按年份筛选球队胜率"""
    resp = await client.get("/analysis/team-stats?year=2022")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    # 2022 世界杯有 32 队参赛
    assert len(data["data"]) > 0


@pytest.mark.asyncio
async def test_team_stats_top_n(client):
    """只返回前 N 名"""
    resp = await client.get("/analysis/team-stats?top=5")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["data"]) <= 5


@pytest.mark.asyncio
async def test_team_detail_stats(client):
    """单支球队详细统计"""
    resp = await client.get("/analysis/team-stats/Argentina")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert data["data"]["team"] == "Argentina"


@pytest.mark.asyncio
async def test_team_detail_not_found(client):
    """不存在的球队返回 404"""
    resp = await client.get("/analysis/team-stats/NonExistentTeam12345")
    assert resp.status_code == 404


@pytest.mark.asyncio
async def test_head_to_head(client):
    """两队历史交锋"""
    resp = await client.get("/analysis/team-stats/comparison?team_a=Argentina&team_b=France")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "head_to_head" in data["data"]


@pytest.mark.asyncio
async def test_ranking(client):
    """胜率排行榜"""
    resp = await client.get("/analysis/team-stats/ranking")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert isinstance(data["data"], list)
    # 验证胜率排序（降序）
    if len(data["data"]) >= 2:
        assert data["data"][0]["win_rate"] >= data["data"][1]["win_rate"]
