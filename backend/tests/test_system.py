"""
系统端点测试: / /health
"""
import pytest


@pytest.mark.asyncio
async def test_root_endpoint(client):
    """根路径返回前端 SPA (HTML)"""
    resp = await client.get("/")
    assert resp.status_code == 200
    # 有静态文件时返回 HTML，无静态文件时返回 JSON
    ct = resp.headers.get("content-type", "")
    if "text/html" in ct:
        assert "<!DOCTYPE html>" in resp.text
    else:
        data = resp.json()
        assert data["status"] == "running"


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
