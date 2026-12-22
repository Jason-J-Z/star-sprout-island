#!/bin/sh
# 容器入口：自动建库 / 自动升级表结构（init_db.py 是幂等的，不会覆盖孩子进度与改过的密码）
set -e

DB_PATH="${STARSPROUT_DB:-/data/starsprout.sqlite3}"
mkdir -p "$(dirname "$DB_PATH")"

echo "[i] 检查数据库：$DB_PATH"
python scripts/init_db.py

if [ -d assets/icons ] && [ -z "$(ls -A assets/icons 2>/dev/null)" ]; then
    echo "[!] assets/icons 为空，尝试下载素材（需要联网）..."
    python scripts/download_assets.py || echo "[!] 素材下载失败，界面图标会缺失，请手动运行 scripts/download_assets.py"
fi

exec "$@"
