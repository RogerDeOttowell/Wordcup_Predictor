"""
世界杯冠军预测Agent - 后端API服务
基于 FastAPI 构建
"""
import asyncio
import json
import logging
import signal
import time
import uuid
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from schemas import RootResponse, HealthResponse, MetricsResponse

from config import settings
from storage.database import db
from routers import all_routers
from collectors import run_all_collectors
from scheduler import scheduler
from middleware import register_exception_handlers
from cache import RedisCache

# ─────────────────── Sentry 错误追踪（可选） ───────────────────

if settings.sentry_dsn:
    import sentry_sdk
    sentry_sdk.init(
        dsn=settings.sentry_dsn,
        traces_sample_rate=0.1,        # 10% 请求采样
        profiles_sample_rate=0.1,
        enable_tracing=True,
        environment="development" if settings.debug else "production",
    )
    print(f"[Sentry] 已启用，环境: {'development' if settings.debug else 'production'}")

# ──────────────────────── 结构化 JSON 日志 ────────────────────────

class JsonFormatter(logging.Formatter):
    """JSON 格式日志，便于 ELK/Loki 等日志系统采集"""

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "ts": self.formatTime(record, "%Y-%m-%dT%H:%M:%S"),
            "level": record.levelname,
            "logger": record.name,
            "msg": record.getMessage(),
        }
        if hasattr(record, "request_id"):
            log_entry["request_id"] = record.request_id
        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = str(record.exc_info[1])
        return json.dumps(log_entry, ensure_ascii=False)


_handler = logging.StreamHandler()
_handler.setFormatter(JsonFormatter())
logging.root.handlers = [_handler]
logging.root.setLevel(logging.INFO)

logger = logging.getLogger(__name__)

# ─────────────────────── Redis 缓存层（可选） ───────────────────────

cache = RedisCache(settings.redis_url)

# ──────────────────────── 全局指标计数器 ────────────────────────

_metrics = {
    "requests_total": 0,
    "requests_by_status": {},
    "requests_by_path": {},
    "start_time": time.time(),
    "in_flight": 0,
}

_shutting_down = False  # 关闭标志，健康检查用


@asynccontextmanager
async def lifespan(app: FastAPI):
    """应用生命周期管理 — 支持优雅关闭"""
    global _shutting_down

    # 注册 SIGTERM/SIGINT 优雅关闭（Windows 兼容）
    loop = asyncio.get_event_loop()

    def _handle_shutdown(signame):
        global _shutting_down
        if not _shutting_down:
            _shutting_down = True
            logger.info(f"收到 {signame}，开始优雅关闭...")

    try:
        for sig_name in ("SIGTERM", "SIGINT"):
            sig = getattr(signal, sig_name, None)
            if sig:
                loop.add_signal_handler(sig, lambda s=sig_name: _handle_shutdown(s))
    except (NotImplementedError, RuntimeError):
        pass  # Windows 下 add_signal_handler 不可用

    logger.info("正在初始化数据库...")
    await db.connect()
    logger.info("数据库初始化完成")

    # Redis 缓存（可选）
    await cache.connect()

    stats = await db.get_statistics()
    seed_task = None
    if stats["teams"] == 0:
        logger.info("数据库为空，启动后台数据采集...")
        seed_task = asyncio.create_task(_seed_data())
    else:
        logger.info(f"数据库已有数据: {stats}")

    if settings.auto_refresh_enabled:
        scheduler.start(interval=settings.auto_refresh_interval)
        logger.info(f"定时刷新已自动开启，间隔 {settings.auto_refresh_interval}s")

    yield

    # ──── 优雅关闭流程 ────
    _shutting_down = True
    logger.info("关闭调度器...")
    scheduler.stop()

    if seed_task and not seed_task.done():
        logger.info("取消未完成的种子采集任务...")
        seed_task.cancel()
        try:
            await seed_task
        except asyncio.CancelledError:
            pass

    # 等待进行中的请求完成（最多 5 秒）
    in_flight = _metrics.get("in_flight", 0)
    if in_flight > 0:
        logger.info(f"等待 {in_flight} 个进行中请求完成...")
        for _ in range(50):  # 5s / 0.1s = 50 次
            await asyncio.sleep(0.1)
            if _metrics.get("in_flight", 0) == 0:
                break

    await db.close()
    await cache.close()
    logger.info("服务已安全关闭")


async def _seed_data():
    """后台种子数据采集（不阻塞服务启动）"""
    try:
        results = await run_all_collectors()
        for r in results:
            status = "成功" if r["success"] else "失败"
            logger.info(f"  [{r['collector']}] {status} - {r.get('count', 0)} 条")
    except asyncio.CancelledError:
        logger.info("种子采集被取消")
    except Exception as e:
        logger.error(f"种子数据采集异常: {e}")


app = FastAPI(
    title=settings.app_name,
    description="2026世界杯冠军预测Agent数据采集与分析后端",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/docs" if settings.debug else None,
    redoc_url="/redoc" if settings.debug else None,
    openapi_url="/openapi.json" if settings.debug else None,
)


# ──────────────── 中间件 ────────────────

# CORS 中间件（生产环境限制白名单）
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.allowed_origins,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# GZip 响应压缩
app.add_middleware(GZipMiddleware, minimum_size=1024)


@app.middleware("http")
async def metrics_and_request_id(request: Request, call_next):
    """请求指标 + request_id 注入 + in_flight 追踪"""
    request_id = request.headers.get("X-Request-ID", str(uuid.uuid4())[:8])
    request.state.request_id = request_id

    _metrics["requests_total"] += 1
    _metrics["in_flight"] += 1
    path = request.url.path
    _metrics["requests_by_path"][path] = _metrics["requests_by_path"].get(path, 0) + 1

    start = time.monotonic()
    try:
        response = await call_next(request)
        elapsed = time.monotonic() - start

        status = str(response.status_code)
        _metrics["requests_by_status"][status] = _metrics["requests_by_status"].get(status, 0) + 1

        response.headers["X-Request-ID"] = request_id
        response.headers["X-Response-Time"] = f"{elapsed:.3f}s"
        return response
    finally:
        _metrics["in_flight"] -= 1


# 注册全局异常处理器
register_exception_handlers(app)

# 注册所有路由
for router in all_routers:
    app.include_router(router)


@app.get("/health", tags=["系统"], response_model=HealthResponse)
async def health():
    """轻量健康检查（单条SQL，适合高频探活）"""
    if _shutting_down:
        return JSONResponse(
            status_code=503,
            content={"status": "shutting_down"},
        )
    try:
        async with db.conn.execute("SELECT 1") as cursor:
            await cursor.fetchone()
        return {"status": "healthy"}
    except Exception:
        return JSONResponse(
            status_code=503,
            content={"status": "unhealthy"},
        )


@app.get("/metrics", tags=["系统"], response_model=MetricsResponse)
async def metrics():
    """Prometheus 兼容指标端点"""
    uptime = time.time() - _metrics["start_time"]
    return {
        "uptime_seconds": round(uptime, 1),
        "requests_total": _metrics["requests_total"],
        "requests_by_status": _metrics["requests_by_status"],
        "top_paths": dict(
            sorted(_metrics["requests_by_path"].items(), key=lambda x: x[1], reverse=True)[:10]
        ),
    }


# ── 静态文件服务（前端页面）──────────────────────────────────────────────────
_STATIC_DIR = Path(__file__).parent / "static"
_API_PREFIXES = ("health", "metrics", "teams", "matches", "players", "groups", "collector", "analysis", "prediction", "chat", "live")

if _STATIC_DIR.is_dir():
    app.mount("/assets", StaticFiles(directory=_STATIC_DIR / "assets"), name="static-assets")

    @app.get("/", include_in_schema=False)
    async def serve_root():
        """根路径返回前端 SPA"""
        index = _STATIC_DIR / "index.html"
        return HTMLResponse(index.read_text(encoding="utf-8"))

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """SPA fallback: 非 API 路径返回前端 index.html"""
        # API 路径不拦截，返回 404
        first_segment = full_path.split("/")[0] if full_path else ""
        if first_segment in _API_PREFIXES:
            return JSONResponse(status_code=404, content={"detail": "Not Found"})
        # 尝试返回静态文件
        if full_path:
            file_path = _STATIC_DIR / full_path
            if file_path.is_file():
                from fastapi.responses import FileResponse
                return FileResponse(file_path)
        # 否则返回 SPA 入口
        index = _STATIC_DIR / "index.html"
        return HTMLResponse(index.read_text(encoding="utf-8"))
else:
    # 无静态文件时保留 API 根路径
    @app.get("/", tags=["系统"], response_model=RootResponse)
    async def root():
        """API根路径"""
        return {
            "name": settings.app_name,
            "version": "1.0.0",
            "docs": "/docs" if settings.debug else None,
            "status": "running",
        }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host=settings.host, port=settings.port, reload=settings.debug)
