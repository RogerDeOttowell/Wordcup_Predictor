#!/bin/bash
# ═══════════════════════════════════════════════════════════
#  2026 世界杯冠军预测 Agent - 阿里云一键部署脚本
#  在 Ubuntu 22.04 服务器上运行此脚本即可完成部署
# ═══════════════════════════════════════════════════════════
set -e

echo "============================================"
echo "  世界杯预测 Agent - 一键部署"
echo "============================================"

# ── 1. 安装 Docker ──────────────────────────────────
if ! command -v docker &> /dev/null; then
    echo ""
    echo "[1/6] 安装 Docker..."
    apt-get update -qq
    apt-get install -y -qq ca-certificates curl gnupg lsb-release > /dev/null
    install -m 0755 -d /etc/apt/keyrings
    curl -fsSL https://download.docker.com/linux/ubuntu/gpg | gpg --dearmor -o /etc/apt/keyrings/docker.gpg 2>/dev/null
    chmod a+r /etc/apt/keyrings/docker.gpg
    echo "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu $(lsb_release -cs) stable" > /etc/apt/sources.list.d/docker.list
    apt-get update -qq
    apt-get install -y -qq docker-ce docker-ce-cli containerd.io docker-compose-plugin > /dev/null
    systemctl enable docker
    systemctl start docker
    echo "  ✓ Docker 安装完成"
else
    echo ""
    echo "[1/6] Docker 已安装，跳过"
fi

# ── 2. 安装 Git ─────────────────────────────────────
if ! command -v git &> /dev/null; then
    echo "[2/6] 安装 Git..."
    apt-get install -y -qq git > /dev/null
    echo "  ✓ Git 安装完成"
else
    echo "[2/6] Git 已安装，跳过"
fi

# ── 3. 克隆项目 ─────────────────────────────────────
APP_DIR="/opt/worldcup-predictor"
if [ -d "$APP_DIR" ]; then
    echo "[3/6] 项目已存在，拉取最新代码..."
    cd "$APP_DIR"
    git pull origin master
else
    echo "[3/6] 克隆项目..."
    git clone https://github.com/RogerDeOttowell/Wordcup_Predictor.git "$APP_DIR"
    cd "$APP_DIR"
fi
echo "  ✓ 代码就绪"

# ── 4. 配置环境变量 ──────────────────────────────────
echo "[4/6] 配置环境变量..."
cat > "$APP_DIR/.env" << 'ENVEOF'
# 世界杯预测系统 - 生产环境配置
HOST=0.0.0.0
PORT=8000
DEBUG=true
API_KEY=MyPwd
QWEN_API_KEY=sk-ws-H.RXLILXI.b4HH.MEUCIQC8WOvBoXqxQtwUCe_1xpofylXe_vMkaw2r2LBGK0i85AIgfpKtgb_P0K1yHfPAyh-cjqT7mRp2_Et1NziGXQB0h4U
QWEN_MODEL=qwen-turbo
ENVEOF
echo "  ✓ 环境变量已配置"

# ── 5. 构建并启动容器 ────────────────────────────────
echo "[5/6] 构建 Docker 镜像并启动服务..."
cd "$APP_DIR"
docker compose down 2>/dev/null || true
docker compose up -d --build
echo "  ✓ 服务已启动"

# ── 6. 等待服务就绪 ──────────────────────────────────
echo "[6/6] 等待服务就绪..."
for i in $(seq 1 30); do
    if curl -sf http://localhost:8000/health > /dev/null 2>&1; then
        echo "  ✓ 服务已就绪！"
        break
    fi
    sleep 2
    printf "."
done

# ── 获取服务器 IP ────────────────────────────────────
SERVER_IP=$(curl -sf ifconfig.me 2>/dev/null || hostname -I | awk '{print $1}')

echo ""
echo "============================================"
echo "  ✓ 部署完成！"
echo "============================================"
echo ""
echo "  访问地址: http://${SERVER_IP}:8000"
echo "  管理密码: MyPwd"
echo ""
echo "  首次启动会自动采集数据（约1-2分钟）"
echo "  如果无法访问，请检查安全组是否开放 8000 端口"
echo "============================================"
