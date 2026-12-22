# -*- coding: utf-8 -*-
"""极简 SQLite 访问层（只用 Python 标准库，小白无需安装数据库软件）。

设计取舍：单家庭使用，SQLite 单文件库，备份 = 复制一个文件。
每次操作开一个短连接，避免多线程/长连接带来的锁与句柄问题。
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager

from .config import DB_FILE


@contextmanager
def conn():
    DB_FILE.parent.mkdir(parents=True, exist_ok=True)
    c = sqlite3.connect(str(DB_FILE), timeout=15)
    c.row_factory = sqlite3.Row
    c.execute("PRAGMA foreign_keys=ON")
    c.execute("PRAGMA journal_mode=WAL")
    try:
        yield c
        c.commit()
    except Exception:
        c.rollback()
        raise
    finally:
        c.close()


def q(sql: str, args=()) -> list[dict]:
    """查询，返回 dict 列表"""
    with conn() as c:
        return [dict(r) for r in c.execute(sql, args).fetchall()]


def one(sql: str, args=()) -> dict | None:
    rows = q(sql, args)
    return rows[0] if rows else None


def x(sql: str, args=()):
    """执行写语句，返回 cursor（可取 lastrowid / rowcount）"""
    with conn() as c:
        return c.execute(sql, args)


def val(sql: str, args=(), default=0):
    r = one(sql, args)
    return next(iter(r.values())) if r else default


def executescript(path):
    with conn() as c:
        c.executescript(open(path, encoding="utf-8").read())


def cfg(key: str, cast=str, default=None):
    r = one("SELECT cfg_value FROM sys_config WHERE cfg_key=?", (key,))
    try:
        return cast(r["cfg_value"]) if r else default
    except (ValueError, TypeError):
        return default
