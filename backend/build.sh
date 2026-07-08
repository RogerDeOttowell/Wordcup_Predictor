#!/bin/bash
# Render 构建脚本：安装依赖 + 确保数据目录存在
set -e

echo "=== Installing Python dependencies ==="
pip install --upgrade pip
pip install -r requirements.txt

echo "=== Creating data directory ==="
mkdir -p data

echo "=== Build complete ==="
echo "Static frontend files: $(ls static/ 2>/dev/null | wc -l) files"
