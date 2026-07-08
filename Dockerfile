# ──── 2026世界杯冠军预测Agent - 生产镜像 ────
FROM python:3.12-slim

WORKDIR /app

# 系统依赖（lxml 编译需要）
RUN apt-get update && apt-get install -y --no-install-recommends \
    libxml2-dev libxslt-dev gcc \
    && rm -rf /var/lib/apt/lists/*

# Python 依赖
COPY backend/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# 应用代码
COPY backend/ .

# 数据目录（运行时挂载）
RUN mkdir -p data
VOLUME ["/app/data"]

# 环境变量
ENV HOST=0.0.0.0
ENV PORT=8000
ENV DEBUG=false

EXPOSE 8000

# 生产模式: gunicorn + uvicorn worker
# SQLite 不支持并发写入，单 worker 保证数据安全
CMD ["gunicorn", "main:app", \
     "--worker-class", "uvicorn.workers.UvicornWorker", \
     "--bind", "0.0.0.0:8000", \
     "--workers", "1", \
     "--timeout", "120", \
     "--graceful-timeout", "10", \
     "--access-logfile", "-"]
