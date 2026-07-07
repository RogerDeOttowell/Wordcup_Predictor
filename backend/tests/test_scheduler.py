"""
调度器单元测试
直接测试 DataRefreshScheduler 类的方法
"""
import pytest
import asyncio
from scheduler import DataRefreshScheduler


@pytest.mark.asyncio
async def test_scheduler_initial_state():
    """测试调度器初始状态"""
    s = DataRefreshScheduler()
    assert s.is_running is False
    assert s.enabled is False
    assert s.refresh_count == 0
    assert s.total_new_matches == 0
    assert s.last_refresh is None


@pytest.mark.asyncio
async def test_scheduler_get_status():
    """测试 get_status 返回格式"""
    s = DataRefreshScheduler()
    status = s.get_status()
    assert "enabled" in status
    assert "is_running" in status
    assert "interval_seconds" in status
    assert "refresh_count" in status
    assert status["is_running"] is False


@pytest.mark.asyncio
async def test_scheduler_start_stop():
    """测试启动和停止"""
    s = DataRefreshScheduler()

    # 启动
    s.start(interval=60)
    assert s.is_running is True
    assert s.enabled is True
    assert s.interval_seconds == 60

    # 停止
    s.stop()
    assert s.is_running is False
    assert s.enabled is False

    # 等任务取消
    await asyncio.sleep(0.1)


@pytest.mark.asyncio
async def test_scheduler_double_start():
    """测试重复启动应被忽略"""
    s = DataRefreshScheduler()
    s.start(interval=30)
    assert s.is_running is True

    # 第二次启动应被忽略，但 interval 会被更新
    s.start(interval=60)
    assert s.interval_seconds == 60  # interval 在检查 is_running 前就更新了

    s.stop()
    await asyncio.sleep(0.1)


@pytest.mark.asyncio
async def test_scheduler_stop_idempotent():
    """测试重复停止不会报错"""
    s = DataRefreshScheduler()
    s.stop()  # 未运行时停止
    s.stop()  # 再次停止
    assert s.is_running is False
