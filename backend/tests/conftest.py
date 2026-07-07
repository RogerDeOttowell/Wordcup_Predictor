"""
测试配置和共享 fixtures
"""
import pytest
import pytest_asyncio
from httpx import AsyncClient, ASGITransport


@pytest_asyncio.fixture(scope="session")
async def app():
    """创建测试用 FastAPI 应用"""
    from main import app
    # ASGITransport 不自动触发 lifespan，手动初始化数据库
    from storage.database import db
    if not hasattr(db, 'conn') or db.conn is None:
        await db.connect()
    return app


@pytest_asyncio.fixture
async def client(app):
    """异步 HTTP 测试客户端"""
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://test") as c:
        yield c
