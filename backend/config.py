"""
世界杯预测Agent - 配置模块
"""
import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"
DB_PATH = DATA_DIR / "worldcup.db"


class Settings(BaseSettings):
    """应用配置"""
    # 基本配置
    app_name: str = "世界杯冠军预测Agent"
    debug: bool = False
    host: str = "127.0.0.1"  # 默认仅本机访问，生产环境由反代暴露
    port: int = 8000

    # 数据库
    database_url: str = f"sqlite+aiosqlite:///{DB_PATH}"

    # API Keys (可选，按需配置)
    football_data_api_key: str = os.getenv("FOOTBALL_DATA_API_KEY", "")

    # 管理端点 API Key（保护采集器/调度器等管理接口）
    api_key: str = os.getenv("API_KEY", "")

    # 数据源URL
    # openfootball - 免费公共领域世界杯JSON数据（首选）
    openfootball_base: str = "https://raw.githubusercontent.com/openfootball/worldcup.json/master"
    # 备选API
    worldcup_api_base: str = "https://worldcupjson.online/api"
    fifa_ranking_url: str = "https://www.fifa.com/fifa-world-ranking/men"
    football_data_api: str = "https://api.football-data.org/v4"

    # 定时刷新配置
    auto_refresh_enabled: bool = False      # 是否启动时自动开启定时刷新
    auto_refresh_interval: int = 300        # 刷新间隔(秒)，默认5分钟
    auto_refresh_on_tournament: bool = True # 世界杯期间自动开启

    # CORS 白名单（生产环境限制，debug 模式下允许全部）
    cors_origins: str = os.getenv("CORS_ORIGINS", "")
    # 格式: "https://example.com,https://app.example.com"
    
    # Sentry 错误追踪（生产环境填写 DSN 即可启用）
    sentry_dsn: str = os.getenv("SENTRY_DSN", "")
    
    # Redis 缓存（可选，多 worker 时共享预测缓存）
    redis_url: str = os.getenv("REDIS_URL", "")

    # Qwen 通义千问 API Key（DashScope）
    qwen_api_key: str = os.getenv("QWEN_API_KEY", "")
    qwen_model: str = "qwen-turbo"  # qwen-turbo / qwen-plus / qwen-max

    model_config = {
        "env_file": ".env",
        "env_file_encoding": "utf-8",
    }

    @property
    def allowed_origins(self) -> list[str]:
        """解析 CORS 白名单，debug 模式下返回 ['*']"""
        if self.debug:
            return ["*"]
        if self.cors_origins:
            return [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        # 生产环境未配置时仅允许同源
        return [f"http://127.0.0.1:{self.port}", f"http://localhost:{self.port}"]


settings = Settings()
