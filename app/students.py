# -*- coding: utf-8 -*-
"""孩子档案服务：每个孩子链接对应一份独立的学生档案与私有数据。

家长端每签一条「孩子设备」链接，就在这里新建一个学生，
并初始化它自己的连击、花圃、初始伙伴等数据。
所有业务表都带 student_id，因此不同孩子之间天然隔离。
"""
from __future__ import annotations

from . import db, game
from .auth import hash_pw


def create_student(parent_id: int, name: str, pin: str = "1234") -> int:
    """新建一份孩子档案，返回 student_id。"""
    name = (name or "新小朋友").strip()[:12] or "新小朋友"
    pin = pin or "1234"
    sid = db.x("INSERT INTO student_user(parent_id,name,pin_hash) VALUES(?,?,?)",
               (parent_id, name, hash_pw(pin))).lastrowid

    # 私有数据初始化（与 init_db.py 给第一个孩子开档时保持一致）
    db.x("INSERT OR IGNORE INTO streak_state(student_id) VALUES(?)", (sid,))
    for n in range(1, game.i("garden_plots", 6) + 1):
        db.x("INSERT OR IGNORE INTO garden_plot(student_id,plot_no,growth) VALUES(?,?,0)", (sid, n))
    db.x("INSERT INTO student_sprout(student_id,species_id,is_team) VALUES(?,1,1)", (sid,))
    return sid


def students_of(parent_id: int) -> list[dict]:
    """家长名下的所有孩子（含链接数量），供家长端切换查看。"""
    return db.q("SELECT s.id, s.name, s.star_energy, s.stardust, "
                "(SELECT COUNT(*) FROM device_token d WHERE d.role='kid' AND d.ref_id=s.id) AS links "
                "FROM student_user s WHERE s.parent_id=? ORDER BY s.id", (parent_id,))


def owned(parent_id: int, sid: int) -> bool:
    """校验某个 student_id 是否属于这个家长（防止越权查看）。"""
    return bool(sid) and bool(db.one("SELECT 1 FROM student_user WHERE id=? AND parent_id=?", (sid, parent_id)))
