# -*- coding: utf-8 -*-
"""安全备份数据库（SQLite 在线备份，WAL 模式下也能拿到一致快照）。

为什么不能直接复制文件：本项目开启了 WAL 日志，运行中直接 cp 可能得到
只写了一半的数据库。这个脚本使用 SQLite 官方的 backup API，可以在服务
照常运行时安全备份。

用法（项目根目录）：
    python scripts/backup.py                # 备份到 data/backup/，保留最近 10 份
    python scripts/backup.py --keep 30      # 保留最近 30 份
    python scripts/backup.py --out /tmp     # 备份到指定目录
"""
from __future__ import annotations

import argparse
import sqlite3
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.config import DB_FILE  # noqa: E402


def backup(out_dir: Path, keep: int) -> Path:
    if not DB_FILE.exists():
        raise SystemExit(f"找不到数据库：{DB_FILE}，请先运行 python scripts/init_db.py")
    out_dir.mkdir(parents=True, exist_ok=True)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    target = out_dir / f"starsprout-{stamp}.sqlite3"

    src = sqlite3.connect(f"file:{DB_FILE}?mode=ro", uri=True, timeout=15)
    dst = sqlite3.connect(str(target))
    with dst:
        src.backup(dst)          # 一致快照，服务不用停
    dst.close()
    src.close()

    # 清理旧备份，只留最近 keep 份
    files = sorted(out_dir.glob("starsprout-*.sqlite3"), key=lambda p: p.stat().st_mtime, reverse=True)
    for old in files[keep:]:
        old.unlink()
    size = target.stat().st_size / 1024
    print(f"备份完成：{target}（{size:.0f} KB）")
    print(f"当前共有 {len(list(out_dir.glob('starsprout-*.sqlite3')))} 份备份，保留上限 {keep} 份")
    return target


def main():
    ap = argparse.ArgumentParser(description="备份快乐每一天数据库")
    ap.add_argument("--keep", type=int, default=10, help="保留最近几份备份（默认 10）")
    ap.add_argument("--out", default=str(DB_FILE.parent / "backup"), help="备份目录")
    args = ap.parse_args()
    backup(Path(args.out), max(1, args.keep))


if __name__ == "__main__":
    main()
