#!/usr/bin/env bash
# 宝塔「软件商店 → Supervisor 管理器」的启动脚本。
# 在面板里添加守护进程时，启动命令填：
#   bash /www/wwwroot/star-sprout-island/deploy/bt/run.sh
# 运行目录填：/www/wwwroot/star-sprout-island
# 用户填：root
set -euo pipefail

# 用脚本所在位置反推项目根目录，项目挪到别处也不用改
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
cd "$ROOT"

export STARSPROUT_HOST=127.0.0.1
export STARSPROUT_PORT=8300
export STARSPROUT_DB="$ROOT/data/starsprout.sqlite3"
export TZ=Asia/Shanghai
export PYTHONUNBUFFERED=1

# 启动前先检查库（幂等；首次会自动建库）
"$ROOT/.venv/bin/python" scripts/init_db.py

exec "$ROOT/.venv/bin/python" -m uvicorn app.main:app \
    --host 127.0.0.1 --port 8300 \
    --proxy-headers --forwarded-allow-ips '*'
