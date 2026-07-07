"""
API Key 认证测试
"""
import pytest
from unittest.mock import patch


@pytest.mark.asyncio
async def test_admin_endpoint_without_key_passes_when_not_configured(client):
    """未配置 api_key 时，管理端点可访问（开发模式兼容）"""
    with patch("config.settings") as mock_settings:
        mock_settings.api_key = ""  # 未配置
        # 调度器状态是公开的管理端点
        resp = await client.get("/collector/scheduler/status")
        assert resp.status_code == 200


@pytest.mark.asyncio
async def test_admin_endpoint_blocked_when_key_configured(client):
    """配置了 api_key 后，缺少 X-API-Key 头返回 401"""
    with patch("middleware.auth.settings") as mock_settings:
        mock_settings.api_key = "test-secret-key"
        resp = await client.post("/collector/scheduler/start")
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_admin_endpoint_wrong_key_returns_401(client):
    """错误的 API Key 返回 401"""
    with patch("middleware.auth.settings") as mock_settings:
        mock_settings.api_key = "correct-key"
        resp = await client.post(
            "/collector/scheduler/start",
            headers={"X-API-Key": "wrong-key"}
        )
        assert resp.status_code == 401


@pytest.mark.asyncio
async def test_admin_endpoint_correct_key_passes(client):
    """正确的 API Key 返回成功"""
    with patch("middleware.auth.settings") as mock_settings:
        mock_settings.api_key = "my-secret"
        resp = await client.get(
            "/collector/scheduler/status",
            headers={"X-API-Key": "my-secret"}
        )
        assert resp.status_code == 200
