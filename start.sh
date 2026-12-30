#!/usr/bin/env bash
# FLIP SEVEN · 七连翻 一键启动脚本（macOS / Linux / Git Bash）
set -euo pipefail
cd "$(dirname "$0")"

PY=$(command -v python3 || command -v python || true)
if [ -z "$PY" ]; then
  echo "[错误] 没有找到 Python，请先安装 Python 3.10 或更高版本。" >&2
  exit 1
fi

echo "[1/3] 安装后端依赖..."
"$PY" -m pip install -q -r requirements.txt

if [ ! -f "frontend/dist/index.html" ]; then
  if ! command -v npm >/dev/null 2>&1; then
    echo "[错误] 尚未构建前端，且没有找到 npm，请先安装 Node.js 20+。" >&2
    exit 1
  fi
  echo "[2/3] 安装前端依赖并构建..."
  if [ ! -d "frontend/node_modules" ]; then
    (cd frontend && npm install --no-audit --no-fund)
  fi
  (cd frontend && npm run build)
else
  echo "[2/3] 检测到已构建的前端产物 frontend/dist，跳过构建。"
fi

echo "[3/3] 启动服务：http://127.0.0.1:${PORT:-5000}"
echo "      （按 Ctrl+C 停止；可用环境变量 PORT / HOST 修改端口与监听地址）"
cd backend
exec "$PY" app.py
