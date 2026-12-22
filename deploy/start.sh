#!/usr/bin/env bash
# 通用启动脚本：本地、云服务器、PaaS 平台（注入 PORT 环境变量）都能用
# 用法：bash deploy/start.sh
# 指定端口：STARSPROUT_PORT=9000 bash deploy/start.sh
set -euo pipefail

cd "$(dirname "$0")/.."

PY="python3"
if [ -x ".venv/bin/python" ]; then
    PY=".venv/bin/python"
fi

HOST="${STARSPROUT_HOST:-0.0.0.0}"
# PaaS 平台通常注入 PORT；本项目用自己的 STARSPROUT_PORT，其次回落 PORT
PORT="${STARSPROUT_PORT:-${PORT:-8300}}"
# 导出给 Python 进程，启动自检（app/main.py）才能读到监听地址
export STARSPROUT_HOST="$HOST"
export STARSPROUT_PORT="$PORT"

# 首次启动自动建库（幂等，不会覆盖已有进度）
"$PY" scripts/init_db.py

echo "启动快乐每一天：http://${HOST}:${PORT}"
exec "$PY" -m uvicorn app.main:app \
    --host "$HOST" --port "$PORT" \
    --proxy-headers --forwarded-allow-ips '*'
