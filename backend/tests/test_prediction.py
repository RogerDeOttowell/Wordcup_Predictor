"""
预测引擎端点测试: /prediction/*
"""
import pytest


@pytest.mark.asyncio
async def test_prediction_status(client):
    """预测引擎状态返回矩阵信息"""
    resp = await client.get("/prediction/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "data" in data


@pytest.mark.asyncio
async def test_ranking(client):
    """胜率排行榜返回数据（已移至 analysis 路由，保留此测试作回归）"""
    resp = await client.get("/analysis/team-stats/ranking")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert isinstance(data["data"], list)
    # 验证胜率排序（降序）
    if len(data["data"]) >= 2:
        assert data["data"][0]["win_rate"] >= data["data"][1]["win_rate"]


@pytest.mark.asyncio
async def test_ranking_year_filter(client):
    """胜率按年份筛选"""
    resp = await client.get("/analysis/team-stats/ranking?year=2022")
    assert resp.status_code == 200
    data = resp.json()
    assert len(data["data"]) > 0
