#!/usr/bin/env python3
"""
数据库定时备份脚本
用法:
    python scripts/backup_db.py              # 立即备份一次
    python scripts/backup_db.py --daemon     # 守护模式，每24小时备份一次

通过 docker-compose 或 cron 调用:
    # cron: 每天凌晨3点备份
    0 3 * * * cd /app && python scripts/backup_db.py
"""
import argparse
import shutil
import time
import logging
from datetime import datetime
from pathlib import Path

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [backup] %(levelname)s: %(message)s",
)
logger = logging.getLogger(__name__)

# 路径配置
BACKEND_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = BACKEND_DIR / "data"
DB_FILE = DATA_DIR / "worldcup.db"
BACKUP_DIR = DATA_DIR / "backups"

# 保留最近 7 份备份
MAX_BACKUPS = 7


def backup() -> Path | None:
    """执行一次备份"""
    if not DB_FILE.exists():
        logger.warning(f"数据库文件不存在: {DB_FILE}")
        return None

    BACKUP_DIR.mkdir(parents=True, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    backup_path = BACKUP_DIR / f"worldcup_{timestamp}.db"

    shutil.copy2(DB_FILE, backup_path)
    size_kb = backup_path.stat().st_size / 1024
    logger.info(f"备份完成: {backup_path.name} ({size_kb:.1f} KB)")

    # 清理旧备份
    backups = sorted(BACKUP_DIR.glob("worldcup_*.db"), key=lambda p: p.stat().st_mtime)
    while len(backups) > MAX_BACKUPS:
        old = backups.pop(0)
        old.unlink()
        logger.info(f"清理旧备份: {old.name}")

    return backup_path


def daemon(interval_seconds: int = 86400):
    """守护模式：定时备份"""
    logger.info(f"备份守护进程启动，间隔 {interval_seconds}s")
    while True:
        try:
            backup()
        except Exception as e:
            logger.error(f"备份失败: {e}")
        time.sleep(interval_seconds)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="数据库备份工具")
    parser.add_argument("--daemon", action="store_true", help="守护模式运行")
    parser.add_argument("--interval", type=int, default=86400, help="备份间隔(秒)，默认24小时")
    args = parser.parse_args()

    if args.daemon:
        daemon(args.interval)
    else:
        result = backup()
        if result:
            print(f"OK: {result}")
        else:
            print("SKIP: no database to backup")
