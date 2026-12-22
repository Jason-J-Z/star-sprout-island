# -*- coding: utf-8 -*-
"""一键建立数据库（首次部署第 5 步执行）。

做的事：
  1. 执行 sql/01_schema.sql 建表
  2. 导入原创静态数据（配置 / 24 精灵 / 8 建筑 / 8 关卡 / 题库 / 道具 / 徽章）
  3. 建立种子账号、任务菜单、免登录设备令牌、初始伙伴与花圃

幂等：可反复执行，不会覆盖孩子已有的进度；已有题库题目不会被重复插入。
用法（项目根目录）：python scripts/init_db.py
"""
from __future__ import annotations

import json
import secrets
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import db, game  # noqa: E402
from app.auth import hash_pw  # noqa: E402
from app.config import SQL_DIR  # noqa: E402
from app import seed_data as S  # noqa: E402


def step(msg):
    print(f"  · {msg}")


def ensure_columns():
    """旧库平滑升级：CREATE TABLE IF NOT EXISTS 不会补新列，这里显式补。"""
    dcols = {r["name"] for r in db.q("PRAGMA table_info(device_token)")}
    if "is_fixed" not in dcols:
        db.x("ALTER TABLE device_token ADD COLUMN is_fixed INTEGER NOT NULL DEFAULT 0")
        step("旧库迁移：device_token 补上 is_fixed 列")
    gcols = {r["name"] for r in db.q("PRAGMA table_info(garden_plot)")}
    if "exp" not in gcols:
        db.x("ALTER TABLE garden_plot ADD COLUMN exp INTEGER NOT NULL DEFAULT 0")
        db.x("UPDATE garden_plot SET exp = growth * 25 WHERE species_id IS NOT NULL")
        step("旧库迁移：garden_plot 补上 exp 列（按原成长值折算经验）")
    # v1.3/v1.4：下架没有实际功能的道具，清理道具表与孩子背包里的残留
    removed = db.x("DELETE FROM item_base WHERE item_key IN ('retry','exp_candy','streak_shield')").rowcount
    db.x("DELETE FROM inventory WHERE item_key IN ('retry','exp_candy','streak_shield')")
    if removed:
        step(f"旧库迁移：下架 {removed} 种无效道具并清理对应背包记录")


def build_schema():
    db.executescript(str(SQL_DIR / "01_schema.sql"))
    step("表结构就绪（sql/01_schema.sql）")
    ensure_columns()


def load_subjects():
    """默认语数英三门；已有题库里出现的其他科目自动补建分支，避免旧题目无处可归。"""
    for idx, name in enumerate(S.SUBJECTS):
        db.x("INSERT OR IGNORE INTO quiz_subject(name,sort,is_default) VALUES(?,?,1)", (name, idx))
    auto = db.q("SELECT DISTINCT subject FROM quiz_bank WHERE subject NOT IN "
                "(SELECT name FROM quiz_subject) ORDER BY subject")
    for r in auto:
        db.x("INSERT OR IGNORE INTO quiz_subject(name,sort,is_default) VALUES(?,?,0)",
             (r["subject"], db.val("SELECT COALESCE(MAX(sort),0)+1 FROM quiz_subject")))
    step(f"题库科目分支 {db.val('SELECT COUNT(*) FROM quiz_subject')} 个"
         + (f"（含已有题库自动补建 {len(auto)} 个）" if auto else ""))


def load_static():
    for k, v, memo in S.CONFIG:
        db.x("INSERT INTO sys_config(cfg_key,cfg_value,memo) VALUES(?,?,?) "
             "ON CONFLICT(cfg_key) DO UPDATE SET memo=excluded.memo", (k, v, memo))
    step(f"全局配置 {len(S.CONFIG)} 项")

    for sid, name, theme, rarity, element, intro, weight, feed in S.SPECIES:
        db.x("INSERT INTO sprout_species(id,name,theme,rarity,element,icon,intro,gacha_weight,feed_cost) "
             "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET "
             "name=excluded.name,theme=excluded.theme,rarity=excluded.rarity,element=excluded.element,"
             "icon=excluded.icon,intro=excluded.intro,gacha_weight=excluded.gacha_weight,feed_cost=excluded.feed_cost",
             (sid, name, theme, rarity, element, f"/assets/sprites/{sid:02d}.png", intro, weight, feed))
    step(f"欢乐苗精灵 {len(S.SPECIES)} 只（原创形象 + 原创介绍）")

    for bid, name, intro, cost, need_stage, sort in S.BUILDINGS:
        db.x("INSERT INTO building_base(id,name,icon,intro,cost,need_stage,sort) VALUES(?,?,?,?,?,?,?) "
             "ON CONFLICT(id) DO UPDATE SET name=excluded.name,icon=excluded.icon,intro=excluded.intro,"
             "cost=excluded.cost,need_stage=excluded.need_stage,sort=excluded.sort",
             (bid, name, f"/assets/buildings/{bid:02d}.png", intro, cost, need_stage, sort))
    step(f"岛屿建筑 {len(S.BUILDINGS)} 座")

    for sid, name, theme, icon, cnt, pass_score, dust, intro in S.STAGES:
        db.x("INSERT INTO stage_base(id,name,theme,icon,question_count,pass_score,reward_dust,intro,sort) "
             "VALUES(?,?,?,?,?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET name=excluded.name,theme=excluded.theme,"
             "icon=excluded.icon,question_count=excluded.question_count,pass_score=excluded.pass_score,"
             "reward_dust=excluded.reward_dust,intro=excluded.intro,sort=excluded.sort",
             (sid, name, theme, f"/assets/icons/{icon}.svg", cnt, pass_score, dust, intro, sid))
    step(f"云梯关卡 {len(S.STAGES)} 关")

    ICONS = {"water": "water-drop", "fertilizer": "sparkles", "hint": "magnifying-glass",
             "gacha_ticket": "two-coins", "name_card": "pencil"}
    for iid, key, name, icon, intro, price, effect in S.ITEMS:
        db.x("INSERT INTO item_base(id,item_key,name,icon,intro,price,effect) VALUES(?,?,?,?,?,?,?) "
             "ON CONFLICT(id) DO UPDATE SET name=excluded.name,icon=excluded.icon,intro=excluded.intro,"
             "price=excluded.price,effect=excluded.effect",
             (iid, key, name, f"/assets/icons/{ICONS.get(key, 'sparkles')}.svg", intro, price, effect))
    step(f"道具 {len(S.ITEMS)} 种")

    BICONS = {"first_checkin": "check-mark", "streak3": "seedling", "streak7": "calendar",
              "streak30": "moon", "species6": "cat", "species12": "open-book",
              "species24": "crown", "stage4": "black-flag", "stage8": "trophy",
              "building4": "block-house", "building8": "castle", "star5000": "star-swirl"}
    for bid, key, name, icon, intro, cond, cv in S.BADGES:
        db.x("INSERT INTO badge_base(id,badge_key,name,icon,intro,cond_type,cond_value) VALUES(?,?,?,?,?,?,?) "
             "ON CONFLICT(id) DO UPDATE SET name=excluded.name,icon=excluded.icon,intro=excluded.intro,"
             "cond_type=excluded.cond_type,cond_value=excluded.cond_value",
             (bid, key, name, f"/assets/icons/{BICONS.get(key, 'medal')}.svg", intro, cond, cv))
    step(f"徽章 {len(S.BADGES)} 枚")

    n = 0
    for subject, diff, question, options, answer, explain, stage_id in S.QUIZZES:
        cur = db.x("INSERT INTO quiz_bank(subject,difficulty,question,options_json,answer,explain,stage_id,enabled) "
                   "SELECT ?,?,?,?,?,?,?,1 WHERE NOT EXISTS(SELECT 1 FROM quiz_bank WHERE question=?)",
                   (subject, diff, question, json.dumps(options, ensure_ascii=False), answer, explain,
                    stage_id, question))
        n += cur.rowcount
    step(f"原创题库共 {db.val('SELECT COUNT(*) FROM quiz_bank')} 题（本次新增 {n} 题）")


def seed_accounts():
    p = db.one("SELECT * FROM parent_user WHERE phone=?", ("13800000000",))
    if p:
        pid = p["id"]
    else:
        pid = db.x("INSERT INTO parent_user(phone,password_hash,family_name) VALUES(?,?,?)",
                   ("13800000000", hash_pw("admin123"), "我们家")).lastrowid
    sid = db.val("SELECT id FROM student_user WHERE parent_id=? ORDER BY id LIMIT 1", (pid,), 0)
    if not sid:
        sid = db.x("INSERT INTO student_user(parent_id,name,pin_hash) VALUES(?,?,?)",
                   (pid, "小朋友", hash_pw("1234"))).lastrowid
    if not db.val("SELECT COUNT(*) FROM task_template WHERE parent_id=?", (pid,), 0):
        for name, icon, cat, weekend, sort in S.TASKS:
            db.x("INSERT INTO task_template(parent_id,task_name,icon,category,weekend_only,sort) "
                 "VALUES(?,?,?,?,?,?)", (pid, name, icon, cat, weekend, sort))
        step("默认任务菜单 8 项")
    db.x("INSERT OR IGNORE INTO streak_state(student_id) VALUES(?)", (sid,))
    for n in range(1, game.i("garden_plots", 6) + 1):
        db.x("INSERT OR IGNORE INTO garden_plot(student_id,plot_no,growth) VALUES(?,?,0)", (sid, n))
    if not db.val("SELECT COUNT(*) FROM student_sprout WHERE student_id=?", (sid,), 0):
        db.x("INSERT INTO student_sprout(student_id,species_id,is_team) VALUES(?,1,1)", (sid,))
        step("开档伙伴「芽芽」已发放")

    # 旧库升级：把建库时的三条固定链接标记为不可启停/删除
    db.x("UPDATE device_token SET is_fixed=1 WHERE label IN ('学习平板','爸爸手机','妈妈手机') "
         "AND is_fixed=0 AND create_time=(SELECT MIN(create_time) FROM device_token)")
    tokens = []
    if not db.val("SELECT COUNT(*) FROM device_token", (), 0):
        for role, ref, label, prefix in [("kid", sid, "学习平板", "kid_"),
                                         ("parent", pid, "爸爸手机", "par_"),
                                         ("parent", pid, "妈妈手机", "par_")]:
            tk = prefix + secrets.token_urlsafe(18)
            db.x("INSERT INTO device_token(token,role,ref_id,label,is_fixed) VALUES(?,?,?,?,1)",
                 (tk, role, ref, label))
            tokens.append((label, tk))
        step("固定免登录设备链接 3 条已签发（不可停用/删除）")
    step(f"种子账号：家长 13800000000 / admin123，孩子 小朋友 / 1234")
    return pid, sid, tokens


def main():
    print("正在建立快乐每一天数据库 ...\n")
    build_schema()
    load_static()
    load_subjects()
    pid, sid, tokens = seed_accounts()
    print(f"\n数据库就绪：{db.DB_FILE}")
    print(f"  静态表：sys_config / sprout_species / building_base / stage_base / quiz_bank / item_base / badge_base")
    print(f"  业务表：parent_user / student_user / checkin_record / star_log / student_sprout / garden_plot ...")
    print(f"  题库总量：{db.val('SELECT COUNT(*) FROM quiz_bank')} 题")
    if tokens:
        print("\n首次登录用的免登录链接（请保存，家长端也能再签发）：")
        for label, tk in tokens:
            path = "/?k=" if label == "学习平板" else "/parent?k="
            print(f"  [{label}] http://127.0.0.1:8300{path}{tk}")
    print("\n也可以用账号密码登录：家长 13800000000 / admin123；孩子 小朋友 / 1234")
    print("⚠ 首次登录后请立刻在家长端「设置」里修改默认密码！")


if __name__ == "__main__":
    main()
