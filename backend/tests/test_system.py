"""
系统端点测试: / /health
"""
import pytest


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """根路径返回应用信息"""
    resp = await client.get("/")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "running"
    assert "name" in data
    assert "version" in data


@pytest.mark.asyncio
async def test_health_check(client):
    """健康检查返回 healthy"""
    resp = await client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] in ("healthy", "unhealthy")


@pytest.mark.asyncio
async def test_nonexistent_endpoint(client):
    """不存在的前端路径返回 SPA (200 HTML)"""
    resp = await client.get("/dashboard")
    assert resp.status_code == 200
    assert "text/html" in resp.headers.get("content-type", "")
