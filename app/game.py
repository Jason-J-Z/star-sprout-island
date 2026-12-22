# -*- coding: utf-8 -*-
"""快乐每一天核心规则引擎。

一条设计主线（沿用「作业激励」类应用的经典共识，但数值与名称全部原创）：
    作业打卡 → 家长审批 → 学能 → 扭蛋/建造/养成 → 收集与闯关更有底气
学能**只能**来自家长审批通过的打卡；闯关、花园、连击产出的是「快乐值」（买道具），
这样孩子想推进主线就只能坚持，游戏不会变成刷分器。
"""
from __future__ import annotations

import datetime as dt
import json
import random

from . import db

DATE_FMT = "%Y-%m-%d"


def today() -> str:
    return dt.date.today().strftime(DATE_FMT)


def cfg(key, cast=str, default=None):
    return db.cfg(key, cast, default)


def i(key, default=0):
    return cfg(key, int, default)


def f(key, default=1.0):
    return cfg(key, float, default)


def s(key, default=""):
    return cfg(key, str, default)


def _json(x, default=None):
    try:
        return json.loads(x) if x else (default if default is not None else [])
    except (ValueError, TypeError):
        return default if default is not None else []


# ---------------------------------------------------------------- 资源账本
def add_star(sid: int, delta: int, reason: str, ref_id=None) -> int:
    cur = db.val("SELECT star_energy FROM student_user WHERE id=?", (sid,), 0)
    new = max(0, cur + delta)
    db.x("UPDATE student_user SET star_energy=? WHERE id=?", (new, sid))
    if delta > 0:
        db.x("UPDATE student_user SET total_star=total_star+? WHERE id=?", (delta, sid))
    db.x("INSERT INTO star_log(student_id,delta,reason,ref_id,balance_after) VALUES(?,?,?,?,?)",
         (sid, delta, reason, ref_id, new))
    return new


def add_dust(sid: int, delta: int) -> int:
    db.x("UPDATE student_user SET stardust=MAX(0, stardust+?) WHERE id=?", (delta, sid))
    return db.val("SELECT stardust FROM student_user WHERE id=?", (sid,), 0)


def add_item(sid: int, key: str, qty: int = 1):
    db.x("INSERT INTO inventory(student_id,item_key,qty) VALUES(?,?,?) "
         "ON CONFLICT(student_id,item_key) DO UPDATE SET qty=qty+excluded.qty",
         (sid, key, qty))


def take_item(sid: int, key: str, qty: int = 1) -> bool:
    have = db.val("SELECT qty FROM inventory WHERE student_id=? AND item_key=?", (sid, key), 0)
    if have < qty:
        return False
    db.x("UPDATE inventory SET qty=qty-? WHERE student_id=? AND item_key=?", (qty, sid, key))
    return True


# ---------------------------------------------------------------- 状态快照
def static_catalog() -> dict:
    return {
        "config": {r["cfg_key"]: r["cfg_value"] for r in db.q("SELECT * FROM sys_config")},
        "species": db.q("SELECT * FROM sprout_species ORDER BY id"),
        "buildings": db.q("SELECT * FROM building_base ORDER BY sort"),
        "stages": db.q("SELECT * FROM stage_base ORDER BY sort"),
        "items": db.q("SELECT * FROM item_base ORDER BY id"),
        "badges": db.q("SELECT * FROM badge_base ORDER BY id"),
    }


def kid_state(sid: int) -> dict:
    u = db.one("SELECT * FROM student_user WHERE id=?", (sid,))
    if not u:
        return {}
    st = db.one("SELECT * FROM streak_state WHERE student_id=?", (sid,)) or {}
    sprouts = db.q("SELECT * FROM student_sprout WHERE student_id=? ORDER BY id", (sid,))
    collected = sorted({r["species_id"] for r in sprouts})
    return {
        "student": {k: u[k] for k in ("id", "name", "star_energy", "stardust", "total_star")},
        "streak": {"current_days": st.get("current_days", 0), "best_days": st.get("best_days", 0),
                   "pending_star": st.get("pending_star", 0),
                   "last_approved_date": st.get("last_approved_date")},
        "sprouts": sprouts,
        "collected": collected,
        "team": [r["id"] for r in sprouts if r["is_team"]],
        "garden": db.q("SELECT * FROM garden_plot WHERE student_id=? ORDER BY plot_no", (sid,)),
        "garden_unlocked": garden_unlocked(sid),
        "buildings": [r["building_id"] for r in
                      db.q("SELECT building_id FROM student_building WHERE student_id=?", (sid,))],
        "stages": db.q("SELECT * FROM stage_progress WHERE student_id=? ORDER BY stage_id", (sid,)),
        "badges": [r["badge_id"] for r in db.q("SELECT badge_id FROM badge_earned WHERE student_id=?", (sid,))],
        "inventory": {r["item_key"]: r["qty"] for r in
                      db.q("SELECT item_key,qty FROM inventory WHERE student_id=? AND qty>0", (sid,))},
        "today_checkin": db.one("SELECT * FROM checkin_record WHERE student_id=? AND task_date=?",
                                (sid, today())),
        "recent_checkins": db.q("SELECT * FROM checkin_record WHERE student_id=? ORDER BY task_date DESC, id DESC LIMIT 500", (sid,)),
        "gacha_recent": db.q("SELECT * FROM gacha_log WHERE student_id=? ORDER BY id DESC LIMIT 8", (sid,)),
        "star_log": db.q("SELECT * FROM star_log WHERE student_id=? ORDER BY id DESC LIMIT 12", (sid,)),
        "date": today(),
    }


# ---------------------------------------------------------------- 打卡与审批
def _is_study_day(date_str: str) -> bool:
    d = dt.date.fromisoformat(date_str)
    return str(d.weekday()) in s("study_weekdays", "0,1,2,3,4").split(",")


def submit_checkin(sid: int, task_ids: list[int]) -> dict:
    d = today()
    old = db.one("SELECT * FROM checkin_record WHERE student_id=? AND task_date=?", (sid, d))
    if old and old["status"] != 1:
        return {"ok": False, "msg": "今天的打卡已经审核过了，不能再修改啦"}
    tasks = db.q("SELECT * FROM task_template WHERE parent_id=(SELECT parent_id FROM student_user WHERE id=?) "
                 "AND enabled=1", (sid,))
    weekday = dt.date.fromisoformat(d).weekday()
    valid = {t["id"]: t for t in tasks if not t["weekend_only"] or weekday >= 5}
    picked = [valid[t] for t in task_ids if t in valid]
    items = [{"id": t["id"], "name": t["task_name"], "icon": t["icon"]} for t in picked]
    quick = 1 if (_is_study_day(d) and dt.datetime.now().strftime("%H:%M") < s("fast_deadline", "21:00")) else 0
    if old:
        db.x("UPDATE checkin_record SET item_json=?, quick_win=?, submit_time=datetime('now','localtime') WHERE id=?",
             (json.dumps(items, ensure_ascii=False), quick, old["id"]))
        rid = old["id"]
    else:
        rid = db.x("INSERT INTO checkin_record(student_id,task_date,item_json,quick_win) VALUES(?,?,?,?)",
                   (sid, d, json.dumps(items, ensure_ascii=False), quick)).lastrowid
    return {"ok": True, "id": rid, "quick_win": quick, "count": len(items),
            "msg": "已交给家长审核，等批准就有学能啦"}


def deduct_options() -> list[int]:
    """家长端批量扣分弹窗允许的分值（默认 2/5/10/20）。"""
    raw = s("deduct_options", "2,5,10,20")
    try:
        return sorted({int(v) for v in raw.split(",") if v.strip().isdigit()})
    except ValueError:
        return [2, 5, 10, 20]


def checkin_deductions(checkin_ids: list[int]) -> dict[int, list[dict]]:
    """按打卡 id 批量取扣减明细，供家长端汇总视图详情弹窗展示。"""
    if not checkin_ids:
        return {}
    ph = ",".join("?" * len(checkin_ids))
    rows = db.q(f"SELECT * FROM checkin_deduction WHERE checkin_id IN ({ph}) ORDER BY id", checkin_ids)
    out: dict[int, list[dict]] = {}
    for r in rows:
        out.setdefault(r["checkin_id"], []).append(r)
    return out


def approve_checkin(rid: int, mode: str, penalty: int = 0, note: str = "", strict_options: bool = True) -> dict:
    r = db.one("SELECT * FROM checkin_record WHERE id=?", (rid,))
    if not r:
        return {"ok": False, "msg": "找不到这条打卡"}
    if r["status"] != 1:
        return {"ok": False, "msg": "这条打卡已经审核过了"}
    sid = r["student_id"]
    st = db.one("SELECT * FROM streak_state WHERE student_id=?", (sid,))
    st = st or {"current_days": 0, "best_days": 0, "last_approved_date": None, "pending_star": 0}

    if mode == "reject":
        note = (note or "").strip()
        if not note:
            return {"ok": False, "msg": "请填写驳回缘由，方便孩子知道哪里需要改进"}
        db.x("UPDATE checkin_record SET status=4, approve_time=datetime('now','localtime'), "
             "approver_note=?, star_final=0, dust_final=0 WHERE id=?", (note[:200], rid))
        # 连击中断
        db.x("INSERT INTO streak_state(student_id,current_days,best_days,last_approved_date,pending_star) "
             "VALUES(?,?,?,?,?) ON CONFLICT(student_id) DO UPDATE SET current_days=0,pending_star=0",
             (sid, 0, st["best_days"], r["task_date"], 0))
        return {"ok": True, "mode": "reject", "msg": "已驳回，本次不发放学能", "star": 0}

    if mode not in ("pass", "deduct"):
        return {"ok": False, "msg": "未知的审核方式"}
    base = i("daily_base_star", 120)
    if mode == "deduct":
        opts = deduct_options()
        if strict_options and penalty not in opts:
            return {"ok": False, "msg": "扣分分值不在允许范围内"}
        if penalty < 0 or penalty >= base:
            return {"ok": False, "msg": f"扣分总和不能达到或超过每日打卡定额上限（{base} 学能），请修改后再提交"}
    quick_star = int(round(base * (f("fast_multiplier", 1.2) - 1))) if (r["quick_win"] and _is_study_day(r["task_date"])) else 0

    # 连击判定：与上次获批日期相邻才续上
    days = 1
    if st["last_approved_date"]:
        gap = (dt.date.fromisoformat(r["task_date"]) - dt.date.fromisoformat(st["last_approved_date"])).days
        days = st["current_days"] + 1 if gap == 1 else 1
    need = i("streak_days", 7)
    is_streak_day = 1 if days % need == 0 else 0
    streak_bonus = i("streak_star", 60) if is_streak_day else 0

    carry_in = st["pending_star"]
    raw = base + quick_star + streak_bonus + carry_in - penalty
    cap = i("daily_cap", 180)
    carry_out = max(0, raw - cap)
    star_final = min(raw, cap)
    dust_final = i("streak_dust", 30) if is_streak_day else 0

    db.x("UPDATE checkin_record SET status=?, approve_time=datetime('now','localtime'), "
         "base_star=?, quick_star=?, penalty=?, streak_bonus=?, carry_in=?, carry_out=?, "
         "star_final=?, dust_final=?, is_streak_day=?, approver_note=? WHERE id=?",
         (3 if mode == "deduct" else 2, base, quick_star, penalty, streak_bonus, carry_in,
          carry_out, star_final, dust_final, is_streak_day, note, rid))

    db.x("INSERT INTO streak_state(student_id,current_days,best_days,last_approved_date,pending_star) "
         "VALUES(?,?,?,?,?) ON CONFLICT(student_id) DO UPDATE SET "
         "current_days=excluded.current_days,best_days=MAX(best_days,excluded.best_days),"
         "last_approved_date=excluded.last_approved_date,pending_star=excluded.pending_star",
         (sid, days, max(days, st["best_days"]), r["task_date"], carry_out))

    add_star(sid, star_final, "checkin" if mode == "pass" else "deduct", rid)
    if dust_final:
        add_dust(sid, dust_final)
    new_badges = check_badges(sid)
    return {"ok": True, "mode": mode, "star": star_final, "dust": dust_final,
            "quick_star": quick_star, "streak_bonus": streak_bonus, "carry_in": carry_in,
            "carry_out": carry_out, "streak_days": days, "new_badges": new_badges,
            "msg": f"审核通过，发放 {star_final} 学能" + (f"（另有 {carry_out} 顺延明天）" if carry_out else "")}


def batch_deduct(rid: int, items: list[dict]) -> dict:
    """家长端批量扣减：一个打卡可针对多条勾选任务分别扣分并写备注。

    规则：
      - 任务必须来自该条打卡勾选的任务，且不能重复选择；
      - 每条扣分只能是规则设置中的 2 / 5 / 10 / 20；
      - 扣分总和不能达到或超过「每日打卡定额上限」(daily_base_star)。
    """
    r = db.one("SELECT * FROM checkin_record WHERE id=?", (rid,))
    if not r:
        return {"ok": False, "msg": "找不到这条打卡"}
    if r["status"] != 1:
        return {"ok": False, "msg": "这条打卡已经审核过了"}
    try:
        checked = json.loads(r["item_json"] or "[]")
    except (ValueError, TypeError):
        checked = []
    valid = {int(x["id"]): str(x["name"]) for x in checked if isinstance(x, dict) and "id" in x}
    if not valid:
        return {"ok": False, "msg": "这条打卡没有勾选任务，无法按任务扣分"}
    opts = deduct_options()
    cap = i("daily_base_star", 120)
    if not isinstance(items, list) or not items:
        return {"ok": False, "msg": "请至少添加一条扣分项"}
    seen, clean = set(), []
    for it in items:
        try:
            tid = int(it.get("task_id"))
            pen = int(it.get("penalty"))
        except (TypeError, ValueError):
            return {"ok": False, "msg": "扣分项格式不正确"}
        if tid not in valid:
            return {"ok": False, "msg": "扣分任务必须是这条打卡里勾选过的任务"}
        if tid in seen:
            return {"ok": False, "msg": "同一项任务不能重复扣分，请删除重复项"}
        if pen not in opts:
            return {"ok": False, "msg": f"扣分分值只能是 {' / '.join(str(v) for v in opts)}"}
        seen.add(tid)
        clean.append({"task_id": tid, "task_name": valid[tid], "penalty": pen,
                      "note": str(it.get("note") or "").strip()[:120]})
    total = sum(x["penalty"] for x in clean)
    if total >= cap:
        return {"ok": False, "msg": f"扣分总和为 {total}，已达到每日打卡定额上限（{cap} 学能），请调低扣分后再提交"}

    summary = "；".join(f"{x['task_name']} -{x['penalty']}" + (f"（{x['note']}）" if x["note"] else "")
                       for x in clean)[:200]
    res = approve_checkin(rid, "deduct", penalty=total, note=summary, strict_options=False)
    if not res.get("ok"):
        return res
    for x in clean:
        db.x("INSERT INTO checkin_deduction(student_id,checkin_id,task_id,task_name,penalty,note) "
             "VALUES(?,?,?,?,?,?)",
             (r["student_id"], rid, x["task_id"], x["task_name"], x["penalty"], x["note"]))
    return {**res, "total_penalty": total, "count": len(clean),
            "msg": f"已批量提交 {len(clean)} 条扣减，共扣 {total} 学能"}


# ---------------------------------------------------------------- 徽章
def check_badges(sid: int) -> list[dict]:
    state = kid_state(sid)
    u = state["student"]
    counts = {
        "checkin": len(db.q("SELECT id FROM checkin_record WHERE student_id=? AND status IN (2,3)", (sid,))),
        "streak": state["streak"]["best_days"],
        "species": len(state["collected"]),
        "stage": len([p for p in state["stages"] if p["cleared"]]),
        "building": len(state["buildings"]),
        "total_star": u["total_star"],
    }
    got = set(state["badges"])
    newly = []
    for b in db.q("SELECT * FROM badge_base"):
        if b["id"] not in got and counts.get(b["cond_type"], 0) >= b["cond_value"]:
            db.x("INSERT OR IGNORE INTO badge_earned(student_id,badge_id) VALUES(?,?)", (sid, b["id"]))
            newly.append({"id": b["id"], "name": b["name"], "icon": b["icon"], "intro": b["intro"]})
    return newly


# ---------------------------------------------------------------- 云朵扭蛋
def gacha(sid: int, use_ticket: bool = False) -> dict:
    energy = db.val("SELECT star_energy FROM student_user WHERE id=?", (sid,), 0)
    cost = i("gacha_cost", 80)
    if use_ticket:
        if not take_item(sid, "gacha_ticket"):
            return {"ok": False, "msg": "没有云朵券啦，需要去快乐商店兑换"}
        cost = 0
    elif energy < cost:
        return {"ok": False, "msg": f"学能不够啦，还差 {cost - energy} 点（学能只能靠完成作业获得）"}
    if cost:
        add_star(sid, -cost, "gacha")

    owned = {r["species_id"] for r in db.q("SELECT species_id FROM student_sprout WHERE student_id=?", (sid,))}
    pool, weights = [], []
    for sp in db.q("SELECT * FROM sprout_species"):
        w = sp["gacha_weight"] * (3 if sp["id"] not in owned else 1)
        pool.append(sp)
        weights.append(w)
    sp = random.choices(pool, weights=weights, k=1)[0]
    is_new = sp["id"] not in owned
    if is_new:
        db.x("INSERT INTO student_sprout(student_id,species_id,is_team) VALUES(?,?,?)",
             (sid, sp["id"], 1 if len(db.q("SELECT id FROM student_sprout WHERE student_id=? AND is_team=1", (sid,))) < i("team_max", 3) else 0))
    else:
        row = db.one("SELECT * FROM student_sprout WHERE student_id=? AND species_id=? ORDER BY id LIMIT 1",
                     (sid, sp["id"]))
        db.x("UPDATE student_sprout SET total_exp=total_exp+?, level=1+MIN(50,(total_exp+?)/100) WHERE id=?",
             (60, 60, row["id"]))
    db.x("INSERT INTO gacha_log(student_id,species_id,is_new,cost) VALUES(?,?,?,?)",
         (sid, sp["id"], 1 if is_new else 0, cost))
    badges = check_badges(sid)
    return {"ok": True, "species": sp, "is_new": is_new, "cost": cost,
            "msg": ("新朋友！" if is_new else "重复的伙伴化作了 60 点经验") , "new_badges": badges}


# ---------------------------------------------------------------- 欢乐苗圃
def garden_unlocked(sid: int) -> int:
    """按云朵扭蛋的图鉴进度解锁花盆。

    图鉴总数（sprout_species 总数，即 garden_plots 上限）决定花盆最多几块，
    已收集到的欢乐苗种数（图鉴进度）决定当前开放几块；已经种下的花盆始终保留可用。
    """
    total_species = max(1, db.val("SELECT COUNT(*) FROM sprout_species"), 1)
    max_plots = min(total_species, max(1, i("garden_plots", total_species)))
    seeds = db.val("SELECT COUNT(DISTINCT species_id) FROM student_sprout WHERE student_id=?", (sid,), 0)
    used = db.val("SELECT COALESCE(MAX(plot_no),0) FROM garden_plot WHERE student_id=? AND species_id IS NOT NULL",
                  (sid,), 0)
    return min(max_plots, max(1, seeds, used))


def garden_action(sid: int, plot_no: int, action: str, species_id: int | None = None) -> dict:
    unlocked = garden_unlocked(sid)
    if not (1 <= plot_no <= unlocked):
        if 1 <= plot_no <= min(max(1, db.val("SELECT COUNT(*) FROM sprout_species")), max(1, i("garden_plots", 24))):
            return {"ok": False, "msg": "这块花盆还没解锁，多收集欢乐苗、推进图鉴进度就能开启"}
        return {"ok": False, "msg": "没有这块花盆"}
    p = db.one("SELECT * FROM garden_plot WHERE student_id=? AND plot_no=?", (sid, plot_no))
    if not p:
        db.x("INSERT INTO garden_plot(student_id,plot_no,growth,exp) VALUES(?,?,0,0)", (sid, plot_no))
        p = db.one("SELECT * FROM garden_plot WHERE student_id=? AND plot_no=?", (sid, plot_no))

    need_exp = max(1, i("garden_harvest_exp", 100))
    step_exp = max(1, need_exp // 4)
    exp = int(p["exp"] or 0)
    growth = min(4, exp // step_exp)

    if action == "plant":
        if p["species_id"]:
            return {"ok": False, "msg": "这块花盆已经种下欢乐苗了"}
        sp = db.one("SELECT * FROM sprout_species WHERE id=?", (species_id,)) if species_id else None
        if not sp:
            return {"ok": False, "msg": "请先选一颗已拥有的欢乐苗种子"}
        if not db.one("SELECT id FROM student_sprout WHERE student_id=? AND species_id=?", (sid, species_id)):
            return {"ok": False, "msg": "还没有这颗欢乐苗种子"}
        db.x("UPDATE garden_plot SET species_id=?, planted_at=?, growth=0, exp=0 WHERE id=?",
             (species_id, today(), p["id"]))
        return {"ok": True, "msg": f"种下了{sp['name']}，初始经验 0，记得浇水施肥哦"}

    if action == "water":
        if not p["species_id"]:
            return {"ok": False, "msg": "先种下一颗欢乐苗种子吧"}
        if p["water_date"] == today():
            return {"ok": False, "msg": "今天已经浇过水啦，明天再来"}
        if exp >= need_exp:
            return {"ok": False, "msg": "已经结出星果，快收获吧"}
        if not take_item(sid, "water"):
            return {"ok": False, "msg": "没有露水壶了，去快乐商店用快乐值换一个"}
        add = i("garden_water_exp", 25)
        newexp = min(need_exp, exp + add)
        db.x("UPDATE garden_plot SET exp=?, growth=?, water_date=? WHERE id=?",
             (newexp, min(4, newexp // step_exp), today(), p["id"]))
        add_dust(sid, i("garden_water_dust", 5))
        return {"ok": True, "exp": newexp, "msg": f"喝饱水，经验 +{add}（当前 {newexp}/{need_exp}）"}

    if action == "fertilizer":
        if not p["species_id"] or exp >= need_exp:
            return {"ok": False, "msg": "现在用不上肥料"}
        if not take_item(sid, "fertilizer"):
            return {"ok": False, "msg": "没有营养肥料了，去快乐商店换一袋吧"}
        add = i("garden_fertilizer_exp", 40)
        newexp = min(need_exp, exp + add)
        db.x("UPDATE garden_plot SET exp=?, growth=? WHERE id=?",
             (newexp, min(4, newexp // step_exp), p["id"]))
        return {"ok": True, "exp": newexp, "msg": f"营养肥料生效，经验 +{add}（当前 {newexp}/{need_exp}）"}

    # 更换种子：已种下的花盆可改种另一颗已拥有的种子，经验清零、当天浇水机会重置
    if action == "reseed":
        if not p["species_id"]:
            return {"ok": False, "msg": "这块花盆还没种下欢乐苗"}
        sp = db.one("SELECT * FROM sprout_species WHERE id=?", (species_id,)) if species_id else None
        if not sp:
            return {"ok": False, "msg": "请先选一颗已拥有的欢乐苗种子"}
        if not db.one("SELECT id FROM student_sprout WHERE student_id=? AND species_id=?", (sid, species_id)):
            return {"ok": False, "msg": "还没有这颗欢乐苗种子"}
        if sp["id"] == p["species_id"]:
            return {"ok": False, "msg": "已经种的是这颗欢乐苗啦"}
        db.x("UPDATE garden_plot SET species_id=?, planted_at=?, water_date=NULL, growth=0, exp=0 WHERE id=?",
             (species_id, today(), p["id"]))
        return {"ok": True, "msg": f"换成了{sp['name']}，经验已清零，从 0 重新开始"}

    if action == "harvest":
        if exp < need_exp:
            return {"ok": False, "msg": f"还没结出星果（需要经验达到 {need_exp}）"}
        dust = i("garden_harvest_dust", 40)
        add_dust(sid, dust)
        for r in db.q("SELECT id FROM student_sprout WHERE student_id=? AND is_team=1", (sid,)):
            db.x("UPDATE student_sprout SET total_exp=total_exp+40 WHERE id=?", (r["id"],))
        db.x("UPDATE garden_plot SET species_id=NULL,planted_at=NULL,water_date=NULL,growth=0,exp=0 WHERE id=?",
             (p["id"],))
        return {"ok": True, "dust": dust, "msg": f"收获星果！得到 {dust} 快乐值，伙伴也长了经验"}

    return {"ok": False, "msg": "未知操作"}


# ---------------------------------------------------------------- 建造 / 养成 / 商店
def unlock_building(sid: int, bid: int) -> dict:
    b = db.one("SELECT * FROM building_base WHERE id=?", (bid,))
    if not b:
        return {"ok": False, "msg": "没有这座建筑"}
    if db.one("SELECT 1 FROM student_building WHERE student_id=? AND building_id=?", (sid, bid)):
        return {"ok": False, "msg": "已经解锁啦"}
    if b["need_stage"]:
        cleared = db.val("SELECT COUNT(*) FROM stage_progress WHERE student_id=? AND cleared=1 AND stage_id<=?",
                         (sid, b["need_stage"]), 0)
        if cleared < b["need_stage"]:
            return {"ok": False, "msg": f"需要先通关云梯第 {b['need_stage']} 关"}
    energy = db.val("SELECT star_energy FROM student_user WHERE id=?", (sid,), 0)
    if energy < b["cost"]:
        return {"ok": False, "msg": f"学能还差 {b['cost'] - energy} 点"}
    add_star(sid, -b["cost"], "build", bid)
    db.x("INSERT INTO student_building(student_id,building_id) VALUES(?,?)", (sid, bid))
    return {"ok": True, "msg": f"「{b['name']}」建成！", "new_badges": check_badges(sid)}


def feed_sprout(sid: int, sprout_id: int) -> dict:
    r = db.one("SELECT * FROM student_sprout WHERE id=? AND student_id=?", (sprout_id, sid))
    if not r:
        return {"ok": False, "msg": "找不到这只欢乐苗精灵"}
    sp = db.one("SELECT * FROM sprout_species WHERE id=?", (r["species_id"],))
    cost = sp["feed_cost"] if sp else 20
    energy = db.val("SELECT star_energy FROM student_user WHERE id=?", (sid,), 0)
    if energy < cost:
        return {"ok": False, "msg": f"学能还差 {cost - energy} 点"}
    add_star(sid, -cost, "feed", sprout_id)
    exp = i("feed_exp", 30)
    newexp = r["total_exp"] + exp
    level = min(50, 1 + newexp // 100)
    star_level = min(5, 1 + (level - 1) // 8)
    db.x("UPDATE student_sprout SET total_exp=?, level=?, star_level=? WHERE id=?",
         (newexp, level, star_level, sprout_id))
    return {"ok": True, "level": level, "star_level": star_level,
            "msg": f"{sp['name']} 长大啦！Lv.{level}" if level > r["level"] else f"{sp['name']} 得到 {exp} 经验"}


def rename_sprout(sid: int, sprout_id: int, nickname: str) -> dict:
    if not take_item(sid, "name_card"):
        return {"ok": False, "msg": "需要一张改名卡"}
    nickname = (nickname or "").strip()[:8]
    if not nickname:
        return {"ok": False, "msg": "昵称不能为空"}
    db.x("UPDATE student_sprout SET nickname=? WHERE id=? AND student_id=?", (nickname, sprout_id, sid))
    return {"ok": True, "msg": f"以后就叫「{nickname}」啦"}


def buy_item(sid: int, key: str, qty: int = 1) -> dict:
    it = db.one("SELECT * FROM item_base WHERE item_key=?", (key,))
    if not it:
        return {"ok": False, "msg": "没有这个道具"}
    qty = max(1, min(20, int(qty)))
    dust = db.val("SELECT stardust FROM student_user WHERE id=?", (sid,), 0)
    cost = it["price"] * qty
    if dust < cost:
        return {"ok": False, "msg": f"快乐值还差 {cost - dust}（闯关和花园可以赚快乐值）"}
    add_dust(sid, -cost)
    add_item(sid, key, qty)
    return {"ok": True, "msg": f"买到 {qty} 个「{it['name']}」"}


# ---------------------------------------------------------------- 云梯闯关
def stage_pass_line(st: dict, total: int) -> int:
    """按关卡原始比例折算及格线；题数随机变化时难度保持一致。"""
    base_total = max(1, st["question_count"])
    return max(1, min(total, round(st["pass_score"] / base_total * total)))


def stage_questions(stage_id: int) -> dict:
    """抽题规则（v1.7）：
    - 每次进入关卡都实时读取 quiz_bank（不缓存），家长刚新增/修改的题目立刻生效；
    - 题数在 [stage_min_questions, stage_max_questions] 间随机；
    - 从「本关题库 stage_id=关卡」与「公共题池 stage_id=0」两处分别随机抽取，
      公共题约占 stage_public_ratio（默认 10%）；
    - 只有一个池有题时全部从该池随机出卷；任何题库不足时不重复出题。
    """
    st = db.one("SELECT * FROM stage_base WHERE id=?", (stage_id,))
    if not st:
        return {"ok": False, "msg": "没有这一关"}
    cols = "id,subject,difficulty,question,options_json,stage_id"
    own = db.q(f"SELECT {cols} FROM quiz_bank WHERE stage_id=? AND enabled=1", (stage_id,))
    pub = db.q(f"SELECT {cols} FROM quiz_bank WHERE stage_id=0 AND enabled=1")

    if not own and not pub:
        return {"ok": False, "msg": "这一关还没有可用题目，请家长在题库管理里补充后再来闯关"}

    lo = max(1, i("stage_min_questions", 5))
    hi = max(lo, i("stage_max_questions", 20))
    ratio = min(0.5, max(0.0, f("stage_public_ratio", 0.1)))
    want = min(random.randint(lo, hi), len(own) + len(pub))

    if not own:
        own_n, pub_n = 0, min(len(pub), want)
    elif not pub:
        own_n, pub_n = min(len(own), want), 0
    else:
        # 约 10% 公共题：有公共题池时至少混入 1 道，同时给本关题留出名额
        pub_n = min(len(pub), max(1, round(want * ratio)), max(1, want - 1))
        own_n = min(len(own), want - pub_n)
        # 本关题库不足时，宁可减少总题数也要保持「本关为主、约 10% 公共题」的构成，
        # 不会用公共题把缺口灌满（否则公共题占比会被放大到 40% 以上）
        if own_n + pub_n < want:
            pub_n = min(len(pub), max(1, round(own_n * ratio / max(0.01, 1 - ratio))))
            own_n = min(len(own), want - pub_n)

    rows = random.sample(own, own_n) + random.sample(pub, pub_n)
    random.shuffle(rows)
    n = len(rows)
    pass_line = stage_pass_line(st, n)
    return {
        "ok": True,
        "stage": {**st, "question_count": n, "pass_score": pass_line,
                  "base_question_count": st["question_count"]},
        "mix": {"total": n, "stage": own_n, "public": pub_n,
                "stage_pool": len(own), "public_pool": len(pub)},
        "questions": [{"id": r["id"], "subject": r["subject"], "question": r["question"],
                       "source": "public" if r["stage_id"] == 0 else "stage",
                       "options": _json(r["options_json"])} for r in rows],
    }


def stage_hint(sid: int, qid: int) -> dict:
    """v1.8：先校验题目再扣提示卡，并返回剩余数量供前端同步显示。"""
    r = db.one("SELECT * FROM quiz_bank WHERE id=?", (qid,))
    if not r:
        return {"ok": False, "msg": "题目不存在"}
    options = _json(r["options_json"])
    wrong = [i for i in range(len(options)) if i != r["answer"]]
    if not wrong:
        return {"ok": False, "msg": "这道题没有可去掉的错误选项"}
    if not take_item(sid, "hint"):
        return {"ok": False, "msg": "没有提示卡了", "hint_left": 0}
    left = db.val("SELECT qty FROM inventory WHERE student_id=? AND item_key='hint'", (sid,), 0)
    return {"ok": True, "remove": random.choice(wrong), "hint_left": left,
            "msg": f"已去掉一个错误选项，剩余提示卡 {left} 张"}


def submit_stage(sid: int, stage_id: int, answers: dict) -> dict:
    st = db.one("SELECT * FROM stage_base WHERE id=?", (stage_id,))
    if not st:
        return {"ok": False, "msg": "没有这一关"}
    ids = [int(k) for k in answers.keys()]
    if not ids:
        return {"ok": False, "msg": "还没有作答"}
    ph = ",".join("?" * len(ids))
    rows = db.q(f"SELECT id,answer,explain,question,options_json FROM quiz_bank WHERE id IN ({ph})", ids)
    score, detail = 0, []
    for r in rows:
        ok = int(answers.get(str(r["id"]), answers.get(r["id"], -1))) == r["answer"]
        score += 1 if ok else 0
        detail.append({"id": r["id"], "question": r["question"], "options": _json(r["options_json"]),
                       "answer": r["answer"], "your": answers.get(str(r["id"]), answers.get(r["id"])),
                       "correct": bool(ok), "explain": r["explain"]})
    total = len(rows)
    pass_line = stage_pass_line(st, total)
    cleared = 1 if score >= pass_line else 0
    stars = min(3, 1 + max(0, score - pass_line) + (1 if score == total else 0)) if cleared else 0
    prog = db.one("SELECT * FROM stage_progress WHERE student_id=? AND stage_id=?", (sid, stage_id))
    first_clear = cleared and not (prog and prog["cleared"])
    dust = (st["reward_dust"] if first_clear else 0) + stars * i("stage_dust_per_star", 10)
    if dust:
        add_dust(sid, dust)
    if not prog:
        db.x("INSERT INTO stage_progress(student_id,stage_id,best_score,stars,cleared,play_count,last_play) "
             "VALUES(?,?,?,?,?,1,datetime('now','localtime'))", (sid, stage_id, score, stars, cleared))
    else:
        db.x("UPDATE stage_progress SET best_score=MAX(best_score,?), stars=MAX(stars,?), "
             "cleared=MAX(cleared,?), play_count=play_count+1, last_play=datetime('now','localtime') "
             "WHERE student_id=? AND stage_id=?", (score, stars, cleared, sid, stage_id))
    db.x("INSERT INTO quiz_attempt(student_id,stage_id,score,total,detail_json) VALUES(?,?,?,?,?)",
         (sid, stage_id, score, total, json.dumps(detail, ensure_ascii=False)))
    return {"ok": True, "score": score, "total": total, "cleared": bool(cleared), "stars": stars,
            "dust": dust, "detail": detail, "pass_score": pass_line,
            "new_badges": check_badges(sid),
            "msg": ("通关！" if cleared else "差一点点，再试一次") + (f" 得到 {dust} 快乐值" if dust else "")}


# ---------------------------------------------------------------- 家长端报表
def parent_report(pid: int, sid: int | None = None) -> dict:
    """家长报告：sid 指定则只看这一个孩子，否则汇总该家长名下所有孩子。

    汇总视图返回 child_stats（每个孩子各自的概况）、带扣减明细的 checkins、
    以及闯关记录 attempts（含 detail_json，供非满分记录查看错题）。
    """
    if sid:
        sids = [sid]
    else:
        sids = [r["id"] for r in db.q("SELECT id FROM student_user WHERE parent_id=? ORDER BY id", (pid,))]
    empty = {"student_id": 0, "students": [], "checkins": [], "child_stats": [],
             "summary": {"total": 0, "approved": 0, "pending": 0, "rejected": 0,
                         "star_sum": 0, "avg_star": 0}, "attempts": []}
    if not sids:
        return empty
    ph = ",".join("?" * len(sids))
    rows = db.q(f"SELECT c.*, s.name AS student_name FROM checkin_record c "
                f"JOIN student_user s ON s.id=c.student_id "
                f"WHERE c.student_id IN ({ph}) ORDER BY c.submit_time DESC, c.id DESC LIMIT 100", sids)
    deductions = checkin_deductions([r["id"] for r in rows])
    for r in rows:
        r["deductions"] = deductions.get(r["id"], [])
    attempts = db.q(f"SELECT a.*, s.name AS student_name FROM quiz_attempt a "
                    f"JOIN student_user s ON s.id=a.student_id "
                    f"WHERE a.student_id IN ({ph}) ORDER BY a.create_time DESC, a.id DESC LIMIT 200", sids)
    child_stats = []
    for st in db.q("SELECT * FROM student_user WHERE id IN (%s) ORDER BY id" % ph, sids):
        c_rows = [r for r in rows if r["student_id"] == st["id"]]
        a_rows = [r for r in attempts if r["student_id"] == st["id"]]
        streak = db.one("SELECT current_days,best_days FROM streak_state WHERE student_id=?", (st["id"],)) or {}
        child_stats.append({
            "id": st["id"], "name": st["name"],
            "star_energy": st["star_energy"], "stardust": st["stardust"], "total_star": st["total_star"],
            "streak": streak.get("current_days", 0), "best_days": streak.get("best_days", 0),
            "checkin_count": len(c_rows),
            "approved": len([r for r in c_rows if r["status"] in (2, 3)]),
            "rejected": len([r for r in c_rows if r["status"] == 4]),
            "deducted": len([r for r in c_rows if r["status"] == 3]),
            "attempt_count": len(a_rows),
            "species_count": db.val("SELECT COUNT(*) FROM student_sprout WHERE student_id=?", (st["id"],), 0),
        })
    return {"student_id": sid or (sids[0] if len(sids) == 1 else 0), "students": sids,
            "child_stats": child_stats,
            "checkins": rows,
            "summary": {
                "total": len(rows),
                "approved": len([r for r in rows if r["status"] in (2, 3)]),
                "pending": len([r for r in rows if r["status"] == 1]),
                "rejected": len([r for r in rows if r["status"] == 4]),
                "star_sum": sum(r["star_final"] or 0 for r in rows),
                "avg_star": round(sum(r["star_final"] or 0 for r in rows) / max(1, len(rows)), 1),
            },
            "attempts": attempts}


def child_records(sid: int, kind: str, page: int = 1, size: int = 10) -> dict:
    """单个孩子的打卡 / 闯关分页数据（按提交时间倒序，供家长端弹窗使用）。"""
    page = max(1, int(page or 1))
    size = max(1, min(50, int(size or 10)))
    offset = (page - 1) * size
    if kind == "attempts":
        total = db.val("SELECT COUNT(*) FROM quiz_attempt WHERE student_id=?", (sid,), 0)
        rows = db.q("SELECT a.*, s.name AS student_name FROM quiz_attempt a "
                    "JOIN student_user s ON s.id=a.student_id WHERE a.student_id=? "
                    "ORDER BY a.create_time DESC, a.id DESC LIMIT ? OFFSET ?", (sid, size, offset))
    else:
        kind = "checkins"
        total = db.val("SELECT COUNT(*) FROM checkin_record WHERE student_id=?", (sid,), 0)
        rows = db.q("SELECT c.*, s.name AS student_name FROM checkin_record c "
                    "JOIN student_user s ON s.id=c.student_id WHERE c.student_id=? "
                    "ORDER BY c.submit_time DESC, c.id DESC LIMIT ? OFFSET ?", (sid, size, offset))
        ded = checkin_deductions([r["id"] for r in rows])
        for r in rows:
            r["deductions"] = ded.get(r["id"], [])
    return {"student_id": sid, "kind": kind, "page": page, "size": size,
            "total": total, "pages": max(1, (total + size - 1) // size), "rows": rows}
