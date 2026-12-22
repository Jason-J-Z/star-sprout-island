# -*- coding: utf-8 -*-
"""极简鉴权：家长密码 + 孩子 PIN + 免登录设备令牌。

面向家庭局域网自用：不引入 JWT / OAuth / 第三方服务，降低小白部署难度。
密码用标准库 pbkdf2_hmac 加盐哈希存储，不存明文。
"""
from __future__ import annotations

import hashlib
import hmac
import secrets

from . import db


def hash_pw(pw: str) -> str:
    salt = secrets.token_hex(8)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()
    return f"{salt}${dk}"


def verify_pw(pw: str, stored: str) -> bool:
    try:
        salt, dk = stored.split("$", 1)
        calc = hashlib.pbkdf2_hmac("sha256", pw.encode(), bytes.fromhex(salt), 120_000).hex()
        return hmac.compare_digest(calc, dk)
    except Exception:
        return False


def identity(token: str | None) -> dict | None:
    """设备令牌 → {'role': 'kid'|'parent', 'id': 学生/家长 id, 'name': ...}"""
    if not token:
        return None
    r = db.one("SELECT * FROM device_token WHERE token=? AND enabled=1", (token,))
    if not r:
        return None
    who = {"role": r["role"], "id": r["ref_id"], "label": r["label"]}
    if r["role"] == "kid":
        s = db.one("SELECT name FROM student_user WHERE id=?", (r["ref_id"],))
        who["name"] = s["name"] if s else "小朋友"
    else:
        p = db.one("SELECT family_name FROM parent_user WHERE id=?", (r["ref_id"],))
        who["name"] = p["family_name"] if p else "家长"
    return who


def login_parent(phone: str, password: str) -> dict | None:
    p = db.one("SELECT * FROM parent_user WHERE phone=?", (phone,))
    if p and verify_pw(password, p["password_hash"]):
        return {"role": "parent", "id": p["id"], "name": p["family_name"]}
    t = db.one("SELECT * FROM device_token WHERE token=? AND role='parent' AND enabled=1", (phone,))
    if t:
        return identity(t["token"])
    return None


def login_kid(name: str, pin: str) -> dict | None:
    for s in db.q("SELECT * FROM student_user"):
        if s["name"] == name and verify_pw(pin, s["pin_hash"]):
            return {"role": "kid", "id": s["id"], "name": s["name"]}
    return None
