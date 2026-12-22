# -*- coding: utf-8 -*-
"""忘记家长密码时用：把家长密码重置成新的（需要有服务器/电脑的操作权限）。

用法（项目根目录）：
    python scripts/reset_parent.py                 # 重置成默认 admin123（不推荐，改完立刻再改）
    python scripts/reset_parent.py --password 我的新密码
    python scripts/reset_parent.py --phone 13900000000 --password 新密码

Docker 部署下：
    docker compose exec starsprout python scripts/reset_parent.py --password 新密码
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402
from app.auth import hash_pw  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="重置家长账号密码")
    ap.add_argument("--phone", default="13800000000", help="家长手机号（默认 13800000000）")
    ap.add_argument("--password", default="admin123", help="新密码，至少 6 位（默认 admin123）")
    args = ap.parse_args()

    if len(args.password) < 6:
        raise SystemExit("新密码至少 6 位")

    p = db.one("SELECT id,phone FROM parent_user WHERE phone=?", (args.phone,))
    if not p:
        raise SystemExit(f"找不到手机号为 {args.phone} 的家长账号，请用家长端「规则设置」里的手机号再试")
    db.x("UPDATE parent_user SET password_hash=? WHERE id=?", (hash_pw(args.password), p["id"]))
    print(f"家长账号 {args.phone} 的密码已重置为：{args.password}")
    print("⚠ 请立刻登录家长端「规则设置」改成你自己记得住的强密码。")
    print("提示：已登录的设备（含免登录链接）不受影响，密码只用于新设备登录。")


if __name__ == "__main__":
    main()
