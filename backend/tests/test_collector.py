"""
采集器API端点测试
"""
import pytest


@pytest.mark.asyncio
async def test_collector_status(client):
    """测试采集器状态列表"""
    resp = await client.get("/collector/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "available_collectors" in data
    assert "teams" in data["available_collectors"]
    assert "matches" in data["available_collectors"]
    assert "database_stats" in data


@pytest.mark.asyncio
async def test_run_unknown_collector(client):
    """测试运行不存在的采集器应报错"""
    resp = await client.post("/collector/run/nonexistent")
    assert resp.status_code == 422
    data = resp.json()
    assert "error" in data or "detail" in data


@pytest.mark.asyncio
async def test_scheduler_status(client):
    """测试调度器状态查询"""
    resp = await client.get("/collector/scheduler/status")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "is_running" in data["data"]
    assert "interval_seconds" in data["data"]


@pytest.mark.asyncio
async def test_scheduler_stop_when_not_running(client):
    """测试调度器未运行时停止应报错"""
    resp = await client.post("/collector/scheduler/stop")
    assert resp.status_code == 422
    data = resp.json()
    assert "error" in data or "detail" in data


@pytest.mark.asyncio
async def test_scheduler_start_and_stop(client):
    """测试调度器启动和停止"""
    # 启动
    resp = await client.post("/collector/scheduler/start?interval=60")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
    assert "message" in data

    # 重复启动应报错
    resp = await client.post("/collector/scheduler/start?interval=60")
    assert resp.status_code == 422

    # 停止
    resp = await client.post("/collector/scheduler/stop")
    assert resp.status_code == 200
    data = resp.json()
    assert data["success"] is True
