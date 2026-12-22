# -*- coding: utf-8 -*-
"""路径与运行配置：全部相对项目根目录，环境变量可覆盖数据库位置。"""
from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = ROOT / "data"
WEB_DIR = ROOT / "web"
ASSETS_DIR = ROOT / "assets"
SQL_DIR = ROOT / "sql"
DB_FILE = Path(os.environ.get("STARSPROUT_DB", str(DATA_DIR / "starsprout.sqlite3")))

HOST = os.environ.get("STARSPROUT_HOST", "127.0.0.1")
PORT = int(os.environ.get("STARSPROUT_PORT", "8300"))
