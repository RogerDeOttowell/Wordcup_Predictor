# 2026 世界杯冠军预测系统

基于蒙特卡洛模拟的世界杯冠军概率预测平台，集成历史数据采集、统计分析与可视化前端。

## 功能概览

### 核心能力

- **蒙特卡洛模拟预测** — 万次模拟计算各队夺冠概率，支持泊松进球模型 + Elo 评分 + 点球大战模型
- **历史回测验证** — 用 2006-2022 历届数据验证算法准确度
- **球队统计分析** — 胜率排行、场均进球、净胜球等多维度统计
- **球队对比** — 雷达图对比两队历史表现，支持历史交锋记录
- **自动数据采集** — 从 openfootball 等开源数据源抓取历史世界杯数据
- **定时刷新调度** — 可配置间隔的自动数据更新

### 技术架构

| 层 | 技术栈 |
|---|---|
| 后端 | Python 3.10+ / FastAPI / aiosqlite / Pydantic V2 |
| 前端 | React 19 / TypeScript / Vite / Recharts |
| 数据库 | SQLite (WAL 模式) |
| 部署 | Docker / 一键启动脚本 |

## 快速开始

### 方式一：一键启动（推荐）

**Windows 用户**：双击项目根目录下的 `启动.bat`

脚本会自动检测 Python 环境、安装依赖、启动服务并打开浏览器。

### 方式二：手动启动

```bash
# 1. 安装后端依赖
cd backend
pip install -r requirements.txt

# 2. 启动后端
python -m uvicorn main:app --host 127.0.0.1 --port 8000

# 3. 访问 http://localhost:8000
```

### 方式三：Docker 部署

```bash
docker-compose up -d
# 访问 http://localhost:8000
```

### 开发模式

```bash
# 后端（热重载）
cd backend
uvicorn main:app --reload --port 8000

# 前端（热重载，端口 5173）
cd frontend
npm install
npm run dev
```

## 页面功能

| 页面 | 路径 | 说明 |
|------|------|------|
| 总览 | `/dashboard` | 数据统计、夺冠概率 Top10、历史胜率排行 |
| 冠军预测 | `/prediction` | 蒙特卡洛模拟（饼图 + 柱状图 + 完整排名表）、回测验证 |
| 球队分析 | `/analysis` | 胜率排行（年份筛选）、球队对比（雷达图 + 历史交锋） |
| 数据管理 | `/data` | 采集器运行、调度器启停、手动刷新 |

## 权限管理

系统区分**普通用户**和**管理员**两种角色：

| 角色 | 功能 |
|------|------|
| 普通用户 | 查看总览、预测、分析页面（只读） |
| 管理员 | 额外可执行数据采集、控制调度器 |

### 配置管理员密钥

1. 编辑 `backend/.env`，填写 API Key（已配置API key "MyPwd"）：

```env
API_KEY=你的密钥
```

2. 重启后端服务
3. 前端点击右上角「🔐 管理员」→ 输入密钥即可解锁管理功能

> 未配置 `API_KEY` 时为开发模式，所有端点免认证。

## API 文档

启动后端后访问 `http://localhost:8000/docs` 查看 Swagger UI（仅 debug 模式可用）。

### 主要端点

```
GET  /health                        健康检查
GET  /metrics                       Prometheus 指标

GET  /teams                         球队列表
GET  /matches                       历史比赛
GET  /players                       球员数据
GET  /groups                        2026 小组赛分组

GET  /analysis/team-stats           球队统计
GET  /analysis/team-stats/ranking   胜率排行
GET  /analysis/team-stats/comparison 球队对比

GET  /prediction/status             预测引擎状态
POST /prediction/simulate           运行蒙特卡洛模拟
GET  /prediction/top/{n}            夺冠概率 Top N
POST /prediction/backtest           回测验证

POST /collector/run-all             运行全部采集器 [管理员]
POST /collector/run/{name}          运行指定采集器 [管理员]
GET  /collector/scheduler/status    调度器状态
POST /collector/scheduler/start     启动定时刷新 [管理员]
POST /collector/scheduler/stop      停止定时刷新 [管理员]
```

> 标注 `[管理员]` 的端点需要 `X-API-Key` 请求头。

## 环境配置

所有配置项支持 `backend/.env` 文件和系统环境变量：

| 变量 | 默认值 | 说明 |
|------|--------|------|
| `API_KEY` | *(空)* | 管理员认证密钥，空则免认证 |
| `CORS_ORIGINS` | *(空)* | CORS 白名单，逗号分隔 |
| `SENTRY_DSN` | *(空)* | Sentry 错误追踪 DSN |
| `REDIS_URL` | *(空)* | Redis 缓存地址 |
| `FOOTBALL_DATA_API_KEY` | *(空)* | football-data.org API Key |
| `DEBUG` | `false` | 调试模式（启用 Swagger UI 等） |

## 项目结构

```
predictor/
├── backend/
│   ├── main.py              # FastAPI 入口
│   ├── config.py            # 配置管理
│   ├── cache.py             # Redis 缓存层
│   ├── engine.py            # 预测引擎核心
│   ├── scheduler.py         # 定时刷新调度器
│   ├── routers/             # API 路由
│   ├── collectors/          # 数据采集器
│   ├── storage/             # 数据库操作
│   ├── middleware/          # 认证/日志/错误处理
│   ├── alembic/             # 数据库迁移
│   ├── tests/               # 单元测试 (29 个)
│   └── data/                # SQLite 数据库
├── frontend/
│   ├── src/
│   │   ├── pages/           # 页面组件
│   │   ├── components/      # 通用组件
│   │   ├── hooks/           # 自定义 hooks
│   │   └── api.ts           # API 客户端
│   └── vite.config.ts       # Vite 配置
├── docker-compose.yml       # Docker 编排
├── Dockerfile               # 容器镜像
├── 启动.bat                  # Windows 一键启动
└── README.md
```

## 运行测试

```bash
cd backend
python -m pytest tests/ -v
```
