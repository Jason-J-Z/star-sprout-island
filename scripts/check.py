# -*- coding: utf-8 -*-
"""一键自检（部署第 7 步）：检查素材、数据库、接口与核心玩法闭环。

用法（服务已启动、在项目根目录）：
    python scripts/check.py
    python scripts/check.py --url http://192.168.1.10:8300
注意：自检会真实产生测试打卡、扣减、导入题目与审批记录。
"""
from __future__ import annotations

import argparse
import datetime as dt
import io
import json
import sys
import urllib.error
import urllib.request
from urllib.parse import quote
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from app import db  # noqa: E402

PASS, FAIL = 0, 0


def ok(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  [PASS] {name}" + (f"  {extra}" if extra else ""))
    else:
        FAIL += 1
        print(f"  [FAIL] {name}" + (f"  {extra}" if extra else ""))


def http(base, path, token=None, data=None, method=None, raw=False):
    url = base.rstrip("/") + path
    headers = {"Content-Type": "application/json"}
    if token:
        headers["X-Token"] = token
    req = urllib.request.Request(url, data=json.dumps(data).encode() if data is not None else None,
                                 headers=headers, method=method or ("POST" if data is not None else "GET"))
    with urllib.request.urlopen(req, timeout=20) as r:
        body = r.read()
        return body if raw else json.loads(body.decode())


def is_404(base, path, token):
    try:
        http(base, path, token, {})
        return False
    except urllib.error.HTTPError as e:
        return e.code == 404


def http_status(base, path, token, method="DELETE"):
    """返回接口 HTTP 状态码（用于只读保护等异常分支断言）。"""
    req = urllib.request.Request(base.rstrip("/") + path, headers={"X-Token": token}, method=method)
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status
    except urllib.error.HTTPError as e:
        return e.code


def upload(base, path, token, filename, content):
    """模拟 multipart 上传，用于题库 Excel 导入自检。"""
    boundary = "----HappyEverydaySelfCheck"
    payload = (f"--{boundary}\r\nContent-Disposition: form-data; name=\"file\"; filename=\"{filename}\"\r\n"
               f"Content-Type: application/vnd.openxmlformats-officedocument.spreadsheetml.sheet\r\n\r\n").encode()
    payload += content + f"\r\n--{boundary}--\r\n".encode()
    req = urllib.request.Request(base.rstrip("/") + path, data=payload, method="POST",
                                 headers={"X-Token": token,
                                          "Content-Type": f"multipart/form-data; boundary={boundary}"})
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.loads(r.read().decode())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--url", default="http://127.0.0.1:8300")
    a = ap.parse_args()
    base = a.url

    print("\n=== 1. 素材 ===")
    a_dir = ROOT / "assets"
    ok("原创精灵 PNG 24 张", len(list((a_dir / "sprites").glob("*.png"))) == 24)
    ok("原创建筑 PNG 8 张", len(list((a_dir / "buildings").glob("*.png"))) == 8)
    ok("CC BY 图标 57 个", len(list((a_dir / "icons").glob("*.svg"))) == 57)
    ok("着色图标 114 个", len(list((a_dir / "icons" / "color").glob("*.svg"))) == 114)
    ok("原创音效 6 个", len(list((a_dir / "audio").glob("*.wav"))) == 6)
    ok("来源凭证 SOURCES.json", (a_dir / "SOURCES.json").exists())
    ok("致谢文件 CREDITS.md", (ROOT / "CREDITS.md").exists())

    print("\n=== 2. 数据库（v1.3 快乐每一天） ===")
    ok("数据库文件存在", db.DB_FILE.exists(), str(db.DB_FILE))
    tables = [r["name"] for r in db.q("SELECT name FROM sqlite_master WHERE type='table'")]
    ok("表数量 ≥ 24", len([t for t in tables if not t.startswith("sqlite_")]) >= 24,
       f"实际 {len([t for t in tables if not t.startswith('sqlite_')])} 张业务表")
    ok("v1.3 批量扣减明细表 checkin_deduction", "checkin_deduction" in tables)
    ok("v1.3 garden_plot.exp 列",
       "exp" in [r["name"] for r in db.q("PRAGMA table_info(garden_plot)")])
    ok("v1.1 科目分支表 quiz_subject", "quiz_subject" in tables)
    ok("v1.1 device_token.is_fixed 列",
       "is_fixed" in [r["name"] for r in db.q("PRAGMA table_info(device_token)")])
    ok("固定链接 3 条", db.val("SELECT COUNT(*) FROM device_token WHERE is_fixed=1") == 3)
    ok("欢乐苗精灵 24 只", db.val("SELECT COUNT(*) FROM sprout_species") == 24)
    ok("岛屿建筑 8 座", db.val("SELECT COUNT(*) FROM building_base") == 8)
    ok("云梯关卡 8 关", db.val("SELECT COUNT(*) FROM stage_base") == 8)
    ok("原创题库 ≥ 66 题（含 6 道公共题）", db.val("SELECT COUNT(*) FROM quiz_bank") >= 66,
       f"实际 {db.val('SELECT COUNT(*) FROM quiz_bank')} 题")
    ok("公共题池有题", db.val("SELECT COUNT(*) FROM quiz_bank WHERE stage_id=0") >= 1)
    ok("徽章 12 枚", db.val("SELECT COUNT(*) FROM badge_base") == 12)
    items = db.q("SELECT item_key FROM item_base")
    keys = {r["item_key"] for r in items}
    ok("v1.3/v1.4 无效道具已下架，仅保留 5 种有效道具",
       len(items) == 5 and "retry" not in keys and "exp_candy" not in keys and "streak_shield" not in keys,
       f"道具：{', '.join(sorted(keys))}")
    cfg = {r["cfg_key"]: r["cfg_value"] for r in db.q("SELECT * FROM sys_config")}
    ok("v1.3 扣分档位 2/5/10/20 与苗圃经验配置齐全",
       cfg.get("deduct_options") == "2,5,10,20" and cfg.get("garden_water_exp") == "25"
       and cfg.get("garden_fertilizer_exp") == "40" and cfg.get("garden_harvest_exp") == "100")
    kid_tk = db.one("SELECT token FROM device_token WHERE role='kid' AND enabled=1 LIMIT 1")
    par_tk = db.one("SELECT token FROM device_token WHERE role='parent' AND enabled=1 LIMIT 1")
    ok("种子令牌齐全", bool(kid_tk and par_tk))

    print("\n=== 3. 接口与全局改名 ===")
    try:
        h = http(base, "/api/health")
        ok("健康检查 /api/health", h.get("ok") is True and "快乐每一天" in h.get("name", ""), h.get("name", ""))
    except Exception as e:
        ok("健康检查 /api/health", False, str(e))
        print("\n服务没起来？先按教程第 6 步启动服务，再跑自检。")
        sys.exit(1)
    kid, par = kid_tk["token"], par_tk["token"]
    b = http(base, "/api/bootstrap?k=" + kid)
    ok("孩子端启动数据", b.get("ok") is True and len(b["catalog"]["species"]) == 24)
    ok("孩子端目录道具 5 种（无连击护盾）", len(b["catalog"]["items"]) == 5
       and all(x["item_key"] != "streak_shield" for x in b["catalog"]["items"]))
    pb = http(base, "/api/bootstrap?k=" + par)
    ok("家长端启动数据", pb.get("identity", {}).get("role") == "parent")
    page = urllib.request.urlopen(base + "/", timeout=10).read().decode()
    kidjs = urllib.request.urlopen(base + "/app.js", timeout=10).read().decode()
    ok("孩子端页面已改名为快乐每一天", "快乐每一天" in page and "学能" in page and "快乐值" in page
       and "快乐商店" in page and "欢乐苗图鉴" in page and "星芽岛" not in page
       and "欢乐苗圃" in kidjs)
    page2 = urllib.request.urlopen(base + "/parent", timeout=10).read().decode()
    ok("家长端页面已改名", "快乐每一天" in page2 and "星芽岛" not in page2)
    ok("孩子端已取消撤下/出战与原生 prompt 改名",
       "撤下" not in kidjs and "出战" not in kidjs and "prompt(" not in kidjs)
    parjs = urllib.request.urlopen(base + "/parent.js", timeout=10).read().decode()
    ok("家长端含扣减弹窗/查看详情/题库导入且已去难度",
       "批量扣减" in parjs and "查看详情" in parjs and "quizimportopen" in parjs and "难度" not in parjs)

    print("\n=== 4. 核心玩法闭环（重复运行时已做过的动作会显示 SKIP）===")
    def soft(name, r, allow=()):
        msg = str(r.get("msg", ""))
        if r.get("ok") is True:
            ok(name, True, msg)
        elif any(k in msg for k in allow):
            print(f"  [SKIP] {name}  {msg}")
        else:
            ok(name, False, msg)

    tids = [t["id"] for t in b["tasks"][:2]]
    c = http(base, "/api/checkin", kid, {"items": tids})
    soft("提交打卡", c, ("已经审核过",))
    pend = http(base, "/api/parent/checkins?status=1", par)["checkins"]
    if pend:
        ok("家长端看到待审记录（含精确到秒的提交时间）",
           len(pend[0].get("submit_time", "")) >= 19)
        rid = pend[-1]["id"]
        rej = http(base, f"/api/parent/checkin/{rid}/approve", par, {"mode": "reject"})
        ok("v1.3 驳回必须填写缘由", rej.get("ok") is False and "驳回缘由" in rej.get("msg", ""))
        apv = http(base, f"/api/parent/checkin/{rid}/approve", par, {"mode": "pass"})
        ok("家长审核发放学能", apv.get("ok") is True and apv.get("star", 0) > 0,
           f"发放 {apv.get('star')} 学能")
    else:
        print("  [SKIP] 今天已审核过，跳过审批动作")
    st = http(base, "/api/me", kid)["state"]
    ok("学能已入账", st["student"]["star_energy"] >= 0)
    ok("连击状态可读", isinstance(st["streak"]["current_days"], int))

    qs_ = http(base, "/api/stage/1/questions", kid)
    mix = qs_.get("mix", {})
    ok("闯关随机 5~20 题（不含答案）",
       qs_.get("ok") and 5 <= len(qs_["questions"]) <= 20
       and len(qs_["questions"]) == mix.get("total")
       and "answer" not in qs_["questions"][0],
       f"{mix.get('total')} 题 = 本关 {mix.get('stage')} + 公共 {mix.get('public')}")
    ok("混入约 10% 公共题", mix.get("public", 0) >= 1
       and abs(mix.get("public", 0) / max(1, mix.get("total", 1)) - 0.1) <= 0.11)
    ok("抽题不重复且动态及格线",
       len({q["id"] for q in qs_["questions"]}) == len(qs_["questions"])
       and 1 <= qs_["stage"]["pass_score"] <= len(qs_["questions"]))
    sizes = {len(http(base, f"/api/stage/{i}/questions", kid)["questions"]) for i in range(1, 9)}
    ok("各关题数均在 5~20 区间", all(5 <= n <= 20 for n in sizes), f"题数分布 {sorted(sizes)}")
    answers = {}
    for q in qs_["questions"]:
        row = db.one("SELECT answer FROM quiz_bank WHERE id=?", (q["id"],))
        answers[str(q["id"])] = row["answer"]
    sub = http(base, "/api/stage/1/submit", kid, {"answers": answers})
    ok("闯关判分与快乐值奖励", sub.get("ok") and sub["cleared"] and sub["dust"] > 0,
       f"{sub.get('score')}/{sub.get('total')} 题，{sub.get('dust')} 快乐值")
    ok("闯关结果含逐题对错（前端只展示错题）",
       all("correct" in d and "question" in d for d in sub.get("detail", [])))

    buy = http(base, "/api/shop/buy", kid, {"key": "water", "qty": 2})
    soft("快乐值购买道具", buy, ("快乐值还差",))
    ok("下架道具无法购买", http(base, "/api/shop/buy", kid, {"key": "retry", "qty": 1}).get("ok") is False)
    ok("伙伴撤下/出战接口已移除", is_404(base, "/api/sprout/team", kid))
    plant = http(base, "/api/garden", kid, {"plot_no": 1, "action": "plant", "species_id": 1})
    soft("欢乐苗圃种植（初始经验 0）", plant, ("已经种下",))
    p1 = http(base, "/api/me", kid)["state"]["garden"][0]
    ok("种下后经验为 0", not p1.get("species_id") or (p1.get("exp") == 0))
    water = http(base, "/api/garden", kid, {"plot_no": 1, "action": "water"})
    soft("浇水增加经验", water, ("今天已经浇过", "没有露水壶", "已经结出"))
    fert = http(base, "/api/garden", kid, {"plot_no": 1, "action": "fertilizer"})
    soft("施肥增加经验", fert, ("没有营养肥料", "现在用不上肥料"))
    ok("第 2 块花盆未解锁（只有 1 颗欢乐苗种子）",
       http(base, "/api/garden", kid, {"plot_no": 2, "action": "plant", "species_id": 1}).get("ok") is False)
    rs = http(base, "/api/garden", kid, {"plot_no": 1, "action": "reseed", "species_id": 1})
    ok("更换种子接口可用（无合法新种子时友好拒绝）", isinstance(rs.get("ok"), bool), rs.get("msg", ""))
    g = http(base, "/api/gacha", kid, {})
    soft("云朵扭蛋", g, ("学能不够",))
    bd = http(base, "/api/building/unlock", kid, {"id": 1})
    ok("岛屿建造（学能不足时应友好拒绝也可以）", isinstance(bd.get("ok"), bool))
    rg = http(base, "/api/sprout/rename", kid, {"id": 1, "nickname": "自检芽芽"})
    soft("伙伴改名（改名卡不足时友好拒绝）", rg, ("改名卡",))

    print("\n=== 5. 家长端：任务 / 题库 / 链接 ===")
    icons = http(base, "/api/parent/icons", par)
    ok("图标下拉取自 assets/icons", icons.get("ok") and len(icons["icons"]) >= 50,
       f"{len(icons.get('icons', []))} 个")
    subs = http(base, "/api/parent/subjects", par)["subjects"]
    ok("默认分支含语数英", {"语文", "数学", "英语"}.issubset({s["name"] for s in subs}),
       f"共 {len(subs)} 个分支")
    add = http(base, "/api/parent/subjects", par, {"name": "自检临时分支"})
    ok("新增科目分支", add.get("ok") is True)
    sr = http(base, "/api/parent/quizzes?subject=" + quote("数学"), par)
    ok("按科目搜索题库", sr.get("ok") and all(q["subject"] == "数学" for q in sr["quizzes"]),
       f"{len(sr['quizzes'])} 题")
    sr2 = http(base, "/api/parent/quizzes?stage_id=0", par)
    ok("按归属关卡搜索题库", all(q["stage_id"] == 0 for q in sr2["quizzes"]), f"{len(sr2['quizzes'])} 题")
    qadd = http(base, "/api/parent/quizzes", par,
                {"subject": "自检临时分支", "question": "自检：1+1=?",
                 "options": ["1", "2", "3", "4"], "answer": 1, "stage_id": 0, "explain": "自检",
                 "difficulty": 3})
    ok("新增题库（难度不再由前端传入，固定默认 1）", qadd.get("ok") is True
       and db.val("SELECT difficulty FROM quiz_bank WHERE question=?", ("自检：1+1=?",)) == 1)
    qq = http(base, "/api/parent/quizzes?subject=" + quote("自检临时分支"), par)["quizzes"]
    if qq:
        qid = qq[-1]["id"]
        up = http(base, f"/api/parent/quizzes/{qid}", par,
                  {"question": "自检：2+2=?", "options": ["2", "3", "4", "5"],
                   "answer": 2, "stage_id": 0, "enabled": 1}, "PUT")
        changed = http(base, "/api/parent/quizzes?subject=" + quote("自检临时分支"), par)["quizzes"]
        ok("修改题库数据（难度保持不变）", up.get("ok") is True
           and any(q["question"] == "自检：2+2=?" for q in changed))
    dele = http(base, "/api/parent/subjects/" + quote("自检临时分支"), par, None, "DELETE")
    ok("删除分支连带删除该分支题库",
       dele.get("ok") is True and "1 道" in dele.get("msg", ""), dele.get("msg", ""))
    toks = http(base, "/api/parent/tokens", par)["tokens"]
    fixed = [t for t in toks if t["is_fixed"]]
    ok("固定链接 3 条受保护", len(fixed) == 3
       and http(base, f"/api/parent/tokens/{fixed[0]['token']}/toggle", par, {}, "POST").get("ok") is False
       and http(base, f"/api/parent/tokens/{fixed[0]['token']}", par, None, "DELETE").get("ok") is False)
    nt = http(base, "/api/parent/tokens", par, {"label": "自检设备", "role": "kid"})
    ok("生成新链接", nt.get("ok") is True)
    if nt.get("token"):
        tk = nt["token"]
        ok("停用链接", http(base, f"/api/parent/tokens/{tk}/toggle", par, {}, "POST").get("ok") is True)
        ok("启用链接", http(base, f"/api/parent/tokens/{tk}/toggle", par, {}, "POST").get("ok") is True)
        ok("删除链接", http(base, f"/api/parent/tokens/{tk}", par, None, "DELETE").get("ok") is True)
    ts = http(base, "/api/parent/tasks", par)["tasks"]
    if ts:
        before = ts[0]["enabled"]
        r = http(base, f"/api/parent/tasks/{ts[0]['id']}/toggle", par, {}, "POST")
        now = http(base, "/api/parent/tasks", par)["tasks"][0]["enabled"]
        ok("任务勾选式启停", r.get("ok") is True and now != before)
        http(base, f"/api/parent/tasks/{ts[0]['id']}/toggle", par, {}, "POST")  # 还原

    print("\n=== 6. v1.3 批量扣减与汇总视图详情 ===")
    nk = http(base, "/api/parent/tokens", par,
              {"label": "自检扣减孩子平板", "role": "kid", "student_name": "自检扣减娃"})
    nkid, nsid = nk.get("token"), nk.get("student_id")
    ok("建一个独立孩子用于扣减/汇总自检", bool(nkid and nsid))
    if nkid:
        ntasks = http(base, "/api/bootstrap", nkid)["tasks"]
        http(base, "/api/checkin", nkid, {"items": [t["id"] for t in ntasks[:3]]})
        pend2 = http(base, "/api/parent/checkins?status=1&sid=%d" % nsid, par)["checkins"]
        ok("家长端按孩子查看待审打卡", len(pend2) == 1)
        if pend2:
            r2 = pend2[0]
            checked = json.loads(r2["item_json"])
            i0, i1, i2 = checked[0]["id"], checked[1]["id"], checked[2]["id"]
            bad_dup = http(base, f"/api/parent/checkin/{r2['id']}/deduct", par,
                           {"items": [{"task_id": i0, "penalty": 5, "note": "A"},
                                      {"task_id": i0, "penalty": 5, "note": "B"}]})
            ok("扣减弹窗校验：已选任务不能重复", bad_dup.get("ok") is False and "重复" in bad_dup.get("msg", ""))
            bad_opt = http(base, f"/api/parent/checkin/{r2['id']}/deduct", par,
                           {"items": [{"task_id": i0, "penalty": 30, "note": ""}]})
            ok("扣减弹窗校验：分值只能 2/5/10/20", bad_opt.get("ok") is False)
            # 临时把每日打卡定额上限调到 40，验证 20+20+20=60 触发友好拦截
            http(base, "/api/parent/config", par, {"key": "daily_base_star", "value": "40"})
            over = [{"task_id": tid, "penalty": 20, "note": ""} for tid in (i0, i1, i2)]
            bad_over = http(base, f"/api/parent/checkin/{r2['id']}/deduct", par, {"items": over})
            ok("扣减弹窗校验：达到/超出定额上限需修改", bad_over.get("ok") is False
               and "上限" in bad_over.get("msg", ""), bad_over.get("msg", ""))
            http(base, "/api/parent/config", par, {"key": "daily_base_star", "value": "120"})
            good = http(base, f"/api/parent/checkin/{r2['id']}/deduct", par,
                        {"items": [{"task_id": i0, "penalty": 5, "note": "字迹待改进"},
                                   {"task_id": i1, "penalty": 10, "note": "漏了一小题"}]})
            ok("批量扣减提交成功", good.get("ok") is True and good.get("total_penalty") == 15,
               good.get("msg", ""))
            ok("扣减明细已入库（用于汇总视图详情）",
               db.val("SELECT COUNT(*) FROM checkin_deduction WHERE checkin_id=?", (r2["id"],)) == 2)
            ok("扣减记录精确到秒的审核时间",
               len((db.val("SELECT approve_time FROM checkin_record WHERE id=?", (r2["id"],), "") or "")) >= 19)
            rp = http(base, "/api/parent/report?sid=%d" % nsid, par)["report"]
            ok("汇总视图包含按孩子统计 child_stats", len(rp.get("child_stats", [])) == 1
               and rp["child_stats"][0]["name"] == "自检扣减娃")
            row = next((x for x in rp["checkins"] if x["id"] == r2["id"]), None)
            ok("打卡记录含逐条扣减明细", bool(row) and len(row.get("deductions", [])) == 2)
            ok("删除自检扣减孩子链接",
               http(base, f"/api/parent/tokens/{nkid}", par, None, "DELETE").get("ok") is True)

    print("\n=== 7. v1.3 题库 Excel 样例与导入 ===")
    tpl = http(base, "/api/parent/quiz-template", par, raw=True)
    ok("Excel 样例下载成功", tpl[:2] == b"PK" and len(tpl) > 1000, f"{len(tpl)} 字节")
    from openpyxl import load_workbook
    wb = load_workbook(io.BytesIO(tpl))
    ws = wb.active
    headers = [c.value for c in ws[1]]
    ok("样例表头按新增题库格式且无难度列",
       headers == ["科目", "题干", "选项A", "选项B", "选项C", "选项D", "正确答案", "解析"],
       str(headers))
    ok("样例含科目下拉数据验证", len(ws.data_validations.dataValidation) >= 1)
    ws.append(["自检新科目", "自检导入题：3+3=?", "5", "6", "7", "8", "B", "样例导入"])
    ws.append(["数学", "自检导入公共题：4+4=?", "6", "7", "8", "9", "C", "样例导入"])
    buf = io.BytesIO(); wb.save(buf)
    imp = upload(base, "/api/parent/quizzes/import", par, "quiz_test.xlsx", buf.getvalue())
    ok("Excel 导入新增题目且跳过样例行", imp.get("ok") is True and imp.get("added") == 2,
       imp.get("msg", ""))
    ok("导入时自动创建新科目分支", "自检新科目" in imp.get("new_subjects", []))
    ok("导入题目默认归属公共题池",
       db.val("SELECT stage_id FROM quiz_bank WHERE question=?", ("自检导入公共题：4+4=?",)) == 0)
    db.x("DELETE FROM quiz_bank WHERE question IN ('自检导入题：3+3=?','自检导入公共题：4+4=?')")
    db.x("DELETE FROM quiz_subject WHERE name='自检新科目'")

    print("\n=== 8. 多孩子链接数据隔离 ===")
    a0 = http(base, "/api/me", kid)["state"]["student"]
    nk2 = http(base, "/api/parent/tokens", par,
               {"label": "自检二宝平板", "role": "kid", "student_name": "自检二宝"})
    ok("新孩子链接创建独立档案", nk2.get("ok") is True and nk2.get("student_id") != a0["id"])
    if nk2.get("token"):
        nkid2 = nk2["token"]
        st2 = http(base, "/api/me", nkid2)["state"]
        ok("新孩子初始数据独立", st2["student"]["id"] != a0["id"]
           and st2["student"]["star_energy"] == 0 and st2["collected"] == [1]
           and len(st2["garden"]) >= 6 and st2["garden_unlocked"] == 1)
        t2 = http(base, "/api/bootstrap", nkid2)["tasks"]
        if t2:
            http(base, "/api/checkin", nkid2, {"items": [t2[0]["id"]]})
        pend3 = http(base, "/api/parent/checkins?status=1&sid=%d" % nk2["student_id"], par)["checkins"]
        ok("家长端按孩子过滤打卡", any(r.get("student_name") == "自检二宝" for r in pend3))
        if pend3:
            ap = http(base, f"/api/parent/checkin/{pend3[-1]['id']}/approve", par, {"mode": "pass"})
            ok("审批只发到对应孩子", ap.get("ok") is True
               and http(base, "/api/me", nkid2)["state"]["student"]["star_energy"] > 0
               and http(base, "/api/me", kid)["state"]["student"]["star_energy"] == a0["star_energy"])
        rp2 = http(base, "/api/parent/report?sid=%d" % nk2["student_id"], par)["report"]
        ok("报告按孩子隔离", rp2["summary"]["total"] >= 1
           and all(r.get("student_name") == "自检二宝" for r in rp2["checkins"]))
        ok("汇总视图显示多个孩子的数据",
           len(http(base, "/api/parent/report", par)["report"].get("child_stats", [])) >= 2)
        ok("删除新孩子链接", http(base, f"/api/parent/tokens/{nkid2}", par, None, "DELETE").get("ok") is True)

    print("\n=== 9. v1.4/v1.5 分页、提醒、下载与孩子端修复 ===")
    pjs = urllib.request.urlopen(base + "/parent.js", timeout=10).read().decode()
    ok("家长端任务菜单已取消复选框", 'type="checkbox"' not in pjs and "tasktoggle" in pjs)
    ok("家长端审核提醒与分页入口齐全",
       "reviewpending" in pjs and "reviewpage" in pjs and "pending_count" in pjs)
    ok("Excel 样例改为浏览器原生链接下载",
       "quiz-template?k=" in pjs and 'download="quiz_template.xlsx"' in pjs
       and "downloadQuizTemplate" not in pjs)
    ok("数据查看孩子记录改为内联面板且已取消弹窗",
       "child-records" in pjs and "childkind" in pjs and "childpage" in pjs
       and "child-panel" in pjs and "modalChildDetail" not in pjs and "childDlg" not in pjs)
    ok("驳回弹窗已去掉连击护盾说明", "连击护盾可保" not in pjs)
    ok("孩子端苗圃按钮横排且不显示经验增量",
       "garden-acts" in kidjs and "浇水 +25" not in kidjs and "施肥 +40" not in kidjs)
    ok("孩子端今日任务分页与云朵券校验", "recentpage" in kidjs and "没有云朵券" in kidjs)
    ok("孩子端徽章图标路径已修复",
       "b.icon.replace('/assets/icons/color/tint_'" not in kidjs
       and "b.icon.replace('/assets/icons/', '').replace('.svg', '')" in kidjs)
    badge_ok = True
    for r in db.q("SELECT icon FROM badge_base"):
        name = r["icon"].replace("/assets/icons/", "").replace(".svg", "")
        if not (ROOT / "assets/icons/color" / f"tint_{name}.svg").exists():
            badge_ok = False
    ok("12 枚徽章着色图标文件齐全", badge_ok)
    tpl = http(base, "/api/parent/quiz-template?k=" + par, raw=True)
    ok("Excel 样例可直接在浏览器通过链接下载", tpl[:2] == b"PK" and len(tpl) > 1000)
    resp_head = urllib.request.urlopen(base + "/api/parent/quiz-template?k=" + par, timeout=10).headers
    ok("样例响应带附件下载头", "attachment" in (resp_head.get("Content-Disposition") or "")
       and "quiz_template.xlsx" in (resp_head.get("Content-Disposition") or ""))
    from openpyxl import load_workbook
    wb_tpl = load_workbook(io.BytesIO(tpl))
    ws_tpl = wb_tpl["题库导入"]
    head_row = [c.value for c in ws_tpl[1]][:8]
    ok("样例表头按新增题库格式且无难度列",
       head_row == ["科目", "题干", "选项A", "选项B", "选项C", "选项D", "正确答案", "解析"])
    dvs = ws_tpl.data_validations.dataValidation
    dv0 = dvs[0] if dvs else None
    subj_names = [r["name"] for r in db.q("SELECT name FROM quiz_subject ORDER BY sort, id")]
    hid = wb_tpl["subjects"] if "subjects" in wb_tpl.sheetnames else None
    ok("科目列为现有分支下拉且允许手输新科目",
       dv0 is not None and dv0.type == "list" and "subjects!$A$1:$A$" in (dv0.formula1 or "")
       and dv0.allow_blank is True and dv0.showErrorMessage is False and dv0.showDropDown is False
       and "A2:A1000" in str(dv0.sqref)
       and hid is not None and hid.sheet_state == "hidden" and subj_names[0] in
       [hid.cell(i, 1).value for i in range(1, len(subj_names) + 1)])

    cfg = {r["cfg_key"]: r["cfg_value"] for r in db.q("SELECT * FROM sys_config")}
    total_sp = db.val("SELECT COUNT(*) FROM sprout_species")
    ok("花盆上限等于图鉴进度总数", int(cfg.get("garden_plots", 0)) == total_sp == 24)
    st0 = http(base, "/api/me", kid)["state"]
    ok("已解锁花盆数与图鉴已收集数一致",
       st0["garden_unlocked"] == min(total_sp, max(1, len(st0["collected"]))))

    db.x("DELETE FROM inventory WHERE student_id=? AND item_key='gacha_ticket'", (st0["student"]["id"],))
    e0 = st0["student"]["star_energy"]
    no_tk = http(base, "/api/gacha", kid, {"use_ticket": True})
    ok("云朵券为 0 时提示去快乐商店兑换且不扣学能",
       no_tk.get("ok") is False and "云朵券" in no_tk.get("msg", "") and "商店" in no_tk.get("msg", "")
       and http(base, "/api/me", kid)["state"]["student"]["star_energy"] == e0)
    db.x("INSERT INTO inventory(student_id,item_key,qty) VALUES(?,'gacha_ticket',1) "
         "ON CONFLICT(student_id,item_key) DO UPDATE SET qty=1", (st0["student"]["id"],))
    with_tk = http(base, "/api/gacha", kid, {"use_ticket": True})
    ok("有云朵券时正常使用且不扣学能", with_tk.get("ok") is True
       and http(base, "/api/me", kid)["state"]["student"]["star_energy"] == e0
       and db.val("SELECT qty FROM inventory WHERE student_id=? AND item_key='gacha_ticket'",
                  (st0["student"]["id"],), 0) == 0)

    sid0 = st0["student"]["id"]
    base_date = dt.date.today()
    made_dates = []
    for i in range(12):
        d = (base_date - dt.timedelta(days=30 + i)).isoformat()
        made_dates.append(d)
        db.x("INSERT OR IGNORE INTO checkin_record(student_id,task_date,item_json,status,submit_time,base_star) "
             "VALUES(?,?,'[]',1,?,120)", (sid0, d, f"2026-01-{i+1:02d} 10:00:00"))
    p1 = http(base, "/api/parent/checkins?page=1&size=10", par)
    p2 = http(base, "/api/parent/checkins?page=2&size=10", par)
    ok("审核打卡每页 10 条且按提交时间倒序分页",
       len(p1["checkins"]) == 10 and p1["pages"] >= 2 and p1["total"] == p2["total"]
       and len(p2["checkins"]) == p1["total"] - 10
       and p1["checkins"][0]["submit_time"] >= p1["checkins"][-1]["submit_time"]
       and p1["checkins"][-1]["submit_time"] >= p2["checkins"][0]["submit_time"])
    ok("未审核打卡数量统计与提醒数据",
       p1["pending_count"] == db.val("SELECT COUNT(*) FROM checkin_record WHERE status=1", (), 0))
    rec1 = http(base, "/api/parent/child-records?sid=%d&kind=checkins&page=1&size=10" % sid0, par)["records"]
    rec2 = http(base, "/api/parent/child-records?sid=%d&kind=checkins&page=2&size=10" % sid0, par)["records"]
    ok("孩子详情打卡记录 10 条/页倒序分页",
       len(rec1["rows"]) == 10 and rec1["pages"] >= 2 and len(rec2["rows"]) == rec1["total"] - 10)
    for d in made_dates:
        db.x("DELETE FROM checkin_record WHERE student_id=? AND task_date=? AND submit_time LIKE '2026-01-%'",
             (sid0, d))

    print("\n=== 10. v1.6 创建提示、导入进度与数据查看只读 ===")
    css = urllib.request.urlopen(base + "/style.css", timeout=10).read().decode()
    ok("生成链接点击添加后立即提示正在创建",
       "id=\"modalBusyTip\"" in pjs and "正在创建孩子独立档案" in pjs
       and "创建中…" in pjs and "正在创建链接" in pjs)
    ok("v1.6 忙碌锁：创建/导入未完成时禁止操作其他功能",
       "function lockModal" in pjs and "function unlockModal" in pjs and "let BUSY" in pjs
       and "if (BUSY)" in pjs and "正在处理，请稍候…" in pjs
       and "is-busy" in pjs and ".modal.is-busy" in css and ".spinner" in css)
    ok("题库导入已去除繁琐说明文案",
       "支持 Excel（.xlsx）或 CSV。格式按" not in pjs
       and "科目列已按现有科目分支做成下拉选项" not in pjs
       and "导入题目默认归属公共题池" not in pjs)
    ok("题库导入带真实上传进度条与结果提示",
       "qImportBox" in pjs and "qImportBar" in pjs and "XMLHttpRequest" in pjs
       and "xhr.upload.onprogress" in pjs and "正在上传" in pjs and "正在解析并写入题库" in pjs
       and "导入成功" in pjs and "导入失败" in pjs
       and ".import-box" in css and ".import-msg" in css)
    bad_imp = upload(base, "/api/parent/quizzes/import", par, "not_quiz.txt", b"hello")
    ok("题库导入失败时返回失败原因",
       bad_imp.get("ok") is False and "xlsx" in bad_imp.get("msg", ""))
    ok("数据查看已取消删除打卡/闯关记录入口",
       "删除打卡" not in pjs.replace("不提供删除打卡记录", "")
       and "删除闯关" not in pjs.replace("不提供删除闯关记录", "")
       and 'data-act="ckdel' not in pjs and 'data-act="attemptdel' not in pjs
       and "只读视图" in pjs)
    ck_before = db.val("SELECT COUNT(*) FROM checkin_record", (), 0)
    at_before = db.val("SELECT COUNT(*) FROM quiz_attempt", (), 0)
    codes = [http_status(base, p, par) for p in
             ("/api/parent/checkins", "/api/parent/checkins/1",
              "/api/parent/attempts", "/api/parent/attempts/1")]
    ok("删除打卡/闯关记录接口被只读保护拒绝（403）",
       all(c == 403 for c in codes), str(codes))
    ok("只读保护后打卡与闯关记录数量不变",
       db.val("SELECT COUNT(*) FROM checkin_record", (), 0) == ck_before
       and db.val("SELECT COUNT(*) FROM quiz_attempt", (), 0) == at_before)

    print("\n=== 11. v1.7 家长端精简与闯关最新题库 ===")
    parent_html = urllib.request.urlopen(base + "/parent", timeout=10).read().decode()
    ok("家长端右上角已移除孩子学能与连击",
       "pEnergy" not in parent_html and "pStreak" not in parent_html
       and "resbar" not in parent_html and "孩子学能" not in parent_html
       and "#pEnergy" not in pjs and "#pStreak" not in pjs)
    vr_start = pjs.index("function viewReport()")
    vr_end = pjs.index("function childPanelHTML()")
    vr = pjs[vr_start:vr_end]
    ok("数据查看仅保留各孩子情况，其余统计与记录列表已删除",
       "各孩子情况" in vr and "childPanelHTML()" in vr
       and all(x not in vr for x in ("通过天数", "累计学能", '<div class="ds">孩子档案', "备份方法",
                                     "reportpage", "reportattemptpage", "<h3 style=\"margin-top:18px\">打卡记录")))
    edit_start = pjs.index("function modalQuizEdit(id)")
    edit_end = pjs.index("function modalQuizImport()")
    edit_block = pjs[edit_start:edit_end]
    ok("修改题目弹窗已删除描述与启用状态下拉",
       '<p class="sub">' not in edit_block and "eqEnabled" not in pjs
       and "启用状态" not in pjs and "如需换科目请删除后到对应分支新增" not in pjs)

    add_q = http(base, "/api/parent/quizzes", par,
                 {"subject": "数学", "question": "v1.7自检启用状态题", "options": ["1", "2", "3", "4"],
                  "answer": 1, "stage_id": 1, "explain": "自检"})
    q_id = db.val("SELECT id FROM quiz_bank WHERE question=?", ("v1.7自检启用状态题",), 0)
    ok("新增题目成功（用于启用状态保留校验）", add_q.get("ok") is True and q_id > 0)
    db.x("UPDATE quiz_bank SET enabled=0 WHERE id=?", (q_id,))
    upd = http(base, f"/api/parent/quizzes/{q_id}", par,
               {"question": "v1.7自检启用状态题（已改）", "options": ["1", "2", "3", "4"],
                "answer": 2, "stage_id": 1, "explain": "自检"}, "PUT")
    ok("修改题目不传启用状态时保留原状态",
       upd.get("ok") is True and db.val("SELECT enabled FROM quiz_bank WHERE id=?", (q_id,), -1) == 0)
    db.x("DELETE FROM quiz_bank WHERE id=?", (q_id,))

    saved_enabled = db.q("SELECT id,enabled FROM quiz_bank WHERE stage_id IN (0,1)")
    db.x("UPDATE quiz_bank SET enabled=0 WHERE stage_id IN (0,1)")
    db.x("INSERT INTO quiz_bank(subject,difficulty,question,options_json,answer,explain,stage_id,enabled) "
         "VALUES('数学',1,'v1.7自检本关最新题','[\"甲\", \"乙\"]',0,'自检',1,1)")
    own_new = db.val("SELECT id FROM quiz_bank WHERE question=?", ("v1.7自检本关最新题",), 0)
    db.x("INSERT INTO quiz_bank(subject,difficulty,question,options_json,answer,explain,stage_id,enabled) "
         "VALUES('数学',1,'v1.7自检公共最新题','[\"丙\", \"丁\"]',1,'自检',0,1)")
    pub_new = db.val("SELECT id FROM quiz_bank WHERE question=?", ("v1.7自检公共最新题",), 0)
    qs_new = http(base, "/api/stage/1/questions?t=check", kid)
    got_ids = {q["id"] for q in qs_new.get("questions", [])}
    ok("云梯闯关实时读取题库并从本关+公共题池随机抽取",
       qs_new.get("ok") is True and got_ids == {own_new, pub_new}
       and qs_new.get("mix", {}).get("stage") == 1 and qs_new.get("mix", {}).get("public") == 1
       and {q["source"] for q in qs_new["questions"]} == {"stage", "public"},
       f"{qs_new.get('mix')}")
    db.x("UPDATE quiz_bank SET question=? WHERE id=?", ("v1.7自检本关题已更新", own_new))
    qs_latest = http(base, "/api/stage/1/questions", kid)
    ok("题库修改后再次闯关立即拿到最新题干",
       any(q["id"] == own_new and q["question"] == "v1.7自检本关题已更新" for q in qs_latest.get("questions", [])))
    req_q = urllib.request.Request(base + "/api/stage/1/questions?k=" + kid)
    with urllib.request.urlopen(req_q, timeout=10) as resp_q:
        cc_head = resp_q.headers.get("Cache-Control") or ""
    ok("闯关题目接口禁止缓存（Cache-Control: no-store）", "no-store" in cc_head, cc_head)
    ok("孩子端请求禁用缓存并带时间戳，确保取题库最新数据",
       "cache: 'no-store'" in kidjs and "questions?t=${Date.now()}" in kidjs
       and "cache: 'no-store'" in pjs)
    db.x("DELETE FROM quiz_bank WHERE id IN (?,?)", (own_new, pub_new))
    for r in saved_enabled:
        db.x("UPDATE quiz_bank SET enabled=? WHERE id=?", (r["enabled"], r["id"]))

    print("\n=== 12. v1.8 闯关提示卡扣减同步 ===")
    st_k = http(base, "/api/me", kid)["state"]
    sid_k = st_k["student"]["id"]
    inv_before = db.val("SELECT qty FROM inventory WHERE student_id=? AND item_key='hint'", (sid_k,), 0)
    db.x("INSERT INTO inventory(student_id,item_key,qty) VALUES(?,'hint',3) "
         "ON CONFLICT(student_id,item_key) DO UPDATE SET qty=3", (sid_k,))
    hq = db.one("SELECT id,answer,options_json FROM quiz_bank WHERE stage_id=1 AND enabled=1 ORDER BY id LIMIT 1")
    h1 = http(base, "/api/stage/hint", kid, {"qid": hq["id"]})
    ok("使用提示卡后服务端数量减 1 并返回剩余数量",
       h1.get("ok") is True and h1.get("hint_left") == 2
       and db.val("SELECT qty FROM inventory WHERE student_id=? AND item_key='hint'", (sid_k,), -1) == 2
       and http(base, "/api/me", kid)["state"]["inventory"].get("hint") == 2,
       str(h1))
    ok("提示卡去掉的确实是错误选项",
       h1.get("remove") != hq["answer"] and 0 <= int(h1.get("remove", -1)) < len(json.loads(hq["options_json"])))
    hbad = http(base, "/api/stage/hint", kid, {"qid": 99999999})
    ok("题目不存在时不扣提示卡",
       hbad.get("ok") is False
       and db.val("SELECT qty FROM inventory WHERE student_id=? AND item_key='hint'", (sid_k,), -1) == 2)
    db.x("UPDATE inventory SET qty=0 WHERE student_id=? AND item_key='hint'", (sid_k,))
    h0 = http(base, "/api/stage/hint", kid, {"qid": hq["id"]})
    ok("提示卡为 0 时拒绝且返回剩余 0",
       h0.get("ok") is False and "提示卡" in h0.get("msg", "") and h0.get("hint_left") == 0)
    ok("孩子端提示卡数量按服务端返回值同步并禁用已用题目",
       "hint_left" in kidjs and "G.state.inventory.hint = r.hint_left" in kidjs
       and "已使用提示卡" in kidjs)
    if inv_before:
        db.x("UPDATE inventory SET qty=? WHERE student_id=? AND item_key='hint'", (inv_before, sid_k))
    else:
        db.x("DELETE FROM inventory WHERE student_id=? AND item_key='hint'", (sid_k,))

    print(f"\n=== 结果：{PASS} 项通过，{FAIL} 项失败 ===")
    if FAIL:
        print("有失败项，请对照《小白部署教程》第 12 节常见问题排查。")
        sys.exit(1)
    print("ALL PASSED —— 快乐每一天已经可以正常玩啦！")


if __name__ == "__main__":
    main()
