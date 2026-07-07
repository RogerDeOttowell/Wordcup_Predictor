"""
速率限制测试
"""
import pytest


@pytest.mark.asyncio
async def test_rate_limit_allows_burst(client):
    """突发请求在限额内全部通过"""
    results = []
    for _ in range(5):
        resp = await client.post("/prediction/simulate?n=100")
        results.append(resp.status_code)
    # 前 5 次应该都通过（200 或其他非 429 错误）
    assert all(s != 429 for s in results), f"限额内请求被拒绝: {results}"


@pytest.mark.asyncio
async def test_rate_limit_blocks_excess(client):
    """超出限额的请求返回 429 并包含错误详情"""
    # 先消耗全部配额（5 次/分钟）
    for _ in range(6):
        resp = await client.post("/prediction/simulate?n=100")
    # 紧接着的请求应该被限流
    resp = await client.post("/prediction/simulate?n=100")
    assert resp.status_code == 429
    data = resp.json()
    # 自定义错误格式: {success: false, error: {code, message, details}}
    assert data.get("success") is False
    assert "error" in data
    assert data["error"]["code"] == "RATE_LIMITED"
    assert "retry_after_seconds" in data["error"]["details"]
