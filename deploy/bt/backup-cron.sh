#!/usr/bin/env bash
# 给宝塔「计划任务 → Shell 脚本」每天调用，自动备份数据库。
# 脚本内容（在宝塔面板里填）：
#   bash /www/wwwroot/star-sprout-island/deploy/bt/backup-cron.sh
set -euo pipefail

APP="/www/wwwroot/star-sprout-island"
cd "$APP"

if command -v docker >/dev/null 2>&1 && docker ps --format '{{.Names}}' 2>/dev/null | grep -qx 'starsprout'; then
    echo "[i] 检测到 Docker 容器，备份容器里的数据库"
    docker compose exec -T starsprout python scripts/backup.py --keep 7
else
    echo "[i] 未检测到容器，用本地虚拟环境备份"
    "$APP/.venv/bin/python" scripts/backup.py --keep 7
fi

# 备份放在 data/backup/，可在宝塔文件管理器里下载；最近 7 份自动轮换
ls -lt "$APP/data/backup" 2>/dev/null | head -10
