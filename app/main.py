# -*- coding: utf-8 -*-
"""FastAPI 入口：静态页面 + JSON 接口。

启动（项目根目录）：
    python -m uvicorn app.main:app --host 127.0.0.1 --port 8300
"""
from __future__ import annotations

import csv
import io
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, File, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles

from . import auth, db, game, students
from .config import ASSETS_DIR, WEB_DIR

def _startup_safety_notice() -> None:
    """监听非本机地址时打印安全提醒（本地 127.0.0.1 不打扰）。

    很多小白把服务用 0.0.0.0 暴露到公网却忘了改默认密码 admin123，
    这里在启动日志里直接把风险说出来。
    """
    host = os.environ.get("STARSPROUT_HOST", "127.0.0.1").strip().lower()
    if host in ("", "127.0.0.1", "localhost", "::1"):
        return
    print(f"\n[快乐每一天] 服务监听在 {host}：局域网/公网都能访问到。")
    try:
        row = db.one("SELECT password_hash FROM parent_user WHERE phone=?", ("13800000000",))
        if row and auth.verify_pw("admin123", row["password_hash"]):
            print("[快乐每一天] ⚠ 家长账号仍是默认密码 admin123 —— 请先登录家长端「设置」改密码，再对外开放！")
        print("[快乐每一天] 公网长期使用请配合 HTTPS 与定期备份，见 docs/07-发布到公网.md\n")
    except Exception as exc:  # 数据库还没建好时不阻塞启动
        print(f"[快乐每一天] 启动自检跳过（{exc}），如首次运行请先执行 python scripts/init_db.py")


@asynccontextmanager
async def lifespan(_app: FastAPI):
    _startup_safety_notice()
    yield


app = FastAPI(title="快乐每一天 · 作业能量站", version="1.8.0",
              description="原创、无版权风险的儿童作业激励网页游戏；家庭自用，单文件 SQLite。",
              lifespan=lifespan)


@app.middleware("http")
async def api_no_store(request: Request, call_next):
    """v1.7：所有 /api 响应禁止浏览器/代理缓存，保证闯关取到题库最新数据与最新状态。"""
    resp = await call_next(request)
    if request.url.path.startswith("/api/"):
        resp.headers["Cache-Control"] = "no-store"
    return resp


# ---------------------------------------------------------------- 工具
async def body(request: Request) -> dict:
    try:
        return await request.json()
    except Exception:
        return {}


def who(request: Request, role: str | None = None) -> dict:
    token = request.query_params.get("k") or request.headers.get("X-Token")
    ident = auth.identity(token)
    if not ident:
        raise HTTPException(401, "链接里的通行证无效或已失效，请找家长重新签发")
    if role and ident["role"] != role:
        raise HTTPException(403, "这个页面只给" + ("家长" if role == "parent" else "小朋友") + "使用")
    return ident


def kid(request: Request) -> int:
    return who(request, "kid")["id"]


def parent(request: Request) -> int:
    return who(request, "parent")["id"]


def out(result: dict):
    """统一包一层，让前端只需判断 ok 字段"""
    return {**result, "ok": result.get("ok", True)}


# ---------------------------------------------------------------- 基础
@app.get("/api/health")
def health():
    return {"ok": True, "name": "快乐每一天 · 作业能量站",
            "db": str(db.DB_FILE), "tables": db.val("SELECT COUNT(*) FROM sqlite_master WHERE type='table'"),
            "quizzes": db.val("SELECT COUNT(*) FROM quiz_bank")}


@app.post("/api/login")
async def login(request: Request):
    d = await body(request)
    role = d.get("role", "parent")
    ident = (auth.login_parent(d.get("phone", ""), d.get("password", ""))
             if role == "parent" else auth.login_kid(d.get("phone", ""), d.get("password", "")))
    if not ident:
        return {"ok": False, "msg": "账号或密码不对，再试一次"}
    t = db.one("SELECT token FROM device_token WHERE role=? AND ref_id=? AND enabled=1 ORDER BY rowid LIMIT 1",
               (ident["role"], ident["id"]))
    if not t:
        tk = ("kid_" if role == "kid" else "par_") + secrets.token_urlsafe(18)
        db.x("INSERT INTO device_token(token,role,ref_id,label) VALUES(?,?,?,?)",
             (tk, ident["role"], ident["id"], "登录后自动签发"))
    else:
        tk = t["token"]
    return {"ok": True, "token": tk, "identity": ident}


def _pick_student(pid: int, request: Request) -> int:
    """家长端选中的孩子：?sid= 指定且归属校验通过时用指定值，否则取第一个。"""
    raw = request.query_params.get("sid")
    if raw and raw.isdigit():
        sid = int(raw)
        if students.owned(pid, sid):
            return sid
    return db.val("SELECT id FROM student_user WHERE parent_id=? ORDER BY id LIMIT 1", (pid,), 0)


@app.get("/api/bootstrap")
def bootstrap(request: Request):
    ident = who(request)
    data = {"ok": True, "identity": ident, "catalog": game.static_catalog()}
    if ident["role"] == "kid":
        data["state"] = game.kid_state(ident["id"])
        pid = db.val("SELECT parent_id FROM student_user WHERE id=?", (ident["id"],), 0)
        wd = db.val("SELECT strftime('%w', 'now')")
        tasks = db.q("SELECT * FROM task_template WHERE parent_id=? AND enabled=1 ORDER BY sort", (pid,))
        # strftime('%w') 0=周日；weekend_only 只需周六日出现
        tasks = [t for t in tasks if not t["weekend_only"] or wd in ("0", "6")]
        data["tasks"] = tasks
    else:
        sid = _pick_student(ident["id"], request)
        data["state"] = game.kid_state(sid) if sid else {}
        data["tasks"] = db.q("SELECT * FROM task_template WHERE parent_id=? ORDER BY sort", (ident["id"],))
        data["students"] = students.students_of(ident["id"])
        data["selected_sid"] = sid
    return data


@app.get("/api/me")
def me(request: Request):
    return {"ok": True, "state": game.kid_state(kid(request))}


# ---------------------------------------------------------------- 孩子端
@app.post("/api/checkin")
async def checkin(request: Request):
    d = await body(request)
    return out(game.submit_checkin(kid(request), [int(v) for v in d.get("items", [])]))


@app.post("/api/gacha")
async def gacha(request: Request):
    d = await body(request)
    return out(game.gacha(kid(request), bool(d.get("use_ticket"))))


@app.post("/api/garden")
async def garden(request: Request):
    d = await body(request)
    return out(game.garden_action(kid(request), int(d.get("plot_no", 0)), d.get("action", ""),
                                  d.get("species_id")))


@app.post("/api/building/unlock")
async def unlock_building(request: Request):
    d = await body(request)
    return out(game.unlock_building(kid(request), int(d.get("id", 0))))


@app.post("/api/sprout/feed")
async def feed(request: Request):
    d = await body(request)
    return out(game.feed_sprout(kid(request), int(d.get("id", 0))))


@app.post("/api/sprout/rename")
async def rename(request: Request):
    d = await body(request)
    return out(game.rename_sprout(kid(request), int(d.get("id", 0)), d.get("nickname", "")))


@app.post("/api/shop/buy")
async def buy(request: Request):
    d = await body(request)
    return out(game.buy_item(kid(request), d.get("key", ""), int(d.get("qty", 1))))


@app.get("/api/stage/{stage_id}/questions")
def questions(request: Request, stage_id: int):
    kid(request)
    return out(game.stage_questions(stage_id))


@app.post("/api/stage/hint")
async def hint(request: Request):
    d = await body(request)
    return out(game.stage_hint(kid(request), int(d.get("qid", 0))))


@app.post("/api/stage/{stage_id}/submit")
async def submit_stage(request: Request, stage_id: int):
    d = await body(request)
    return out(game.submit_stage(kid(request), stage_id, d.get("answers", {})))


# ---------------------------------------------------------------- 家长端
@app.get("/api/parent/checkins")
def p_checkins(request: Request, status: int = 0, sid: int = 0, page: int = 1, size: int = 10):
    pid = parent(request)
    # 指定 sid 且归属校验通过 → 只看这一个孩子；否则看家长名下所有孩子的打卡
    one_kid = sid and students.owned(pid, sid)
    if one_kid:
        cond, args = " WHERE c.student_id=?", [sid]
    else:
        cond, args = " WHERE s.parent_id=?", [pid]
    base_sql = " FROM checkin_record c JOIN student_user s ON s.id=c.student_id" + cond
    if status:
        cond += " AND c.status=?"
        args.append(status)
        base_sql = " FROM checkin_record c JOIN student_user s ON s.id=c.student_id" + cond
    total = db.val("SELECT COUNT(*)" + base_sql, args, 0)
    pending_count = db.val("SELECT COUNT(*) FROM checkin_record c JOIN student_user s ON s.id=c.student_id" +
                           cond + " AND c.status=1", args, 0)
    page, size = max(1, int(page or 1)), max(1, min(50, int(size or 10)))
    pages = max(1, (total + size - 1) // size)
    if page > pages:
        page = pages
    rows = db.q("SELECT c.*, s.name AS student_name" + base_sql +
                " ORDER BY c.submit_time DESC, c.id DESC LIMIT ? OFFSET ?",
                args + [size, (page - 1) * size])
    ded = game.checkin_deductions([r["id"] for r in rows])
    for r in rows:
        r["deductions"] = ded.get(r["id"], [])
        r["deduct_options"] = game.deduct_options()
        r["daily_base_star"] = game.i("daily_base_star", 120)
    return {"ok": True, "checkins": rows, "total": total, "page": page, "size": size, "pages": pages,
            "pending_count": pending_count, "deduct_options": game.deduct_options()}


@app.post("/api/parent/checkin/{rid}/approve")
async def p_approve(request: Request, rid: int):
    parent(request)
    d = await body(request)
    return out(game.approve_checkin(rid, d.get("mode", "pass"), int(d.get("penalty", 0)), d.get("note", "")))


@app.post("/api/parent/checkin/{rid}/deduct")
async def p_deduct(request: Request, rid: int):
    """批量扣减：按勾选任务逐条扣分并写备注，总和受每日打卡定额上限约束。"""
    parent(request)
    d = await body(request)
    return out(game.batch_deduct(rid, d.get("items", [])))


@app.get("/api/parent/tasks")
def p_tasks(request: Request):
    return {"ok": True, "tasks": db.q("SELECT * FROM task_template WHERE parent_id=? ORDER BY sort", (parent(request),))}


@app.get("/api/parent/icons")
def p_icons(request: Request):
    """列出 assets/icons 下全部图标文件名（不含 .svg），供任务图标下拉选择。"""
    parent(request)
    files = sorted(p.stem for p in (ASSETS_DIR / "icons").glob("*.svg"))
    return {"ok": True, "icons": files}


@app.post("/api/parent/tasks")
async def p_task_add(request: Request):
    pid = parent(request)
    d = await body(request)
    name = (d.get("task_name") or "").strip()[:20]
    if not name:
        return {"ok": False, "msg": "任务名不能为空"}
    if db.val("SELECT COUNT(*) FROM task_template WHERE parent_id=?", (pid,), 0) >= 10:
        return {"ok": False, "msg": "任务菜单最多 10 项，先停用或删掉一项再添加"}
    icons = {p.stem for p in (ASSETS_DIR / "icons").glob("*.svg")}
    icon = d.get("icon", "book-cover")
    if icon not in icons:
        icon = "book-cover"
    sort = db.val("SELECT COALESCE(MAX(sort),0)+1 FROM task_template WHERE parent_id=?", (pid,), 1)
    db.x("INSERT INTO task_template(parent_id,task_name,icon,category,weekend_only,sort) VALUES(?,?,?,?,?,?)",
         (pid, name, icon, d.get("category", "study"),
          1 if d.get("weekend_only") else 0, sort))
    return {"ok": True, "msg": "任务已添加"}


@app.post("/api/parent/tasks/{tid}/toggle")
def p_task_toggle(request: Request, tid: int):
    pid = parent(request)
    db.x("UPDATE task_template SET enabled=1-enabled, weekend_only=weekend_only "
         "WHERE id=? AND parent_id=?", (tid, pid))
    return {"ok": True, "msg": "已切换启用状态"}


@app.delete("/api/parent/tasks/{tid}")
def p_task_del(request: Request, tid: int):
    db.x("DELETE FROM task_template WHERE id=? AND parent_id=?", (tid, parent(request)))
    return {"ok": True, "msg": "任务已删除"}


@app.get("/api/parent/subjects")
def p_subjects(request: Request):
    parent(request)
    rows = db.q("SELECT s.*, (SELECT COUNT(*) FROM quiz_bank b WHERE b.subject=s.name) AS quiz_count "
                "FROM quiz_subject s ORDER BY sort, id")
    return {"ok": True, "subjects": rows}


@app.post("/api/parent/subjects")
async def p_subject_add(request: Request):
    parent(request)
    d = await body(request)
    name = (d.get("name") or "").strip()[:12]
    if not name:
        return {"ok": False, "msg": "科目名不能为空"}
    if db.one("SELECT 1 FROM quiz_subject WHERE name=?", (name,)):
        return {"ok": False, "msg": "这个科目分支已经存在"}
    sort = db.val("SELECT COALESCE(MAX(sort),0)+1 FROM quiz_subject", (), 1)
    db.x("INSERT INTO quiz_subject(name,sort,is_default) VALUES(?,?,0)", (name, sort))
    return {"ok": True, "msg": f"科目分支「{name}」已添加"}


@app.delete("/api/parent/subjects/{name}")
def p_subject_del(request: Request, name: str):
    """删除分支时连带删除该分支全部题目（前端已做弹窗提醒）。"""
    parent(request)
    r = db.one("SELECT * FROM quiz_subject WHERE name=?", (name,))
    if not r:
        return {"ok": False, "msg": "没有这个科目分支"}
    cnt = db.val("SELECT COUNT(*) FROM quiz_bank WHERE subject=?", (name,), 0)
    db.x("DELETE FROM quiz_bank WHERE subject=?", (name,))
    db.x("DELETE FROM quiz_subject WHERE id=?", (r["id"],))
    return {"ok": True, "msg": f"已删除「{name}」分支及其 {cnt} 道题目"}


@app.get("/api/parent/quizzes")
def p_quizzes(request: Request, subject: str = "", stage_id: str = "", kw: str = ""):
    """支持按科目分支、归属关卡、题干/解析关键字组合筛选。"""
    parent(request)
    sql, args = "SELECT * FROM quiz_bank WHERE 1=1", []
    if subject:
        sql += " AND subject=?"
        args.append(subject)
    if str(stage_id) != "":
        try:
            sid = int(stage_id)
        except ValueError:
            sid = -1
        sql += " AND stage_id=?"
        args.append(sid)
    if kw.strip():
        sql += " AND (question LIKE ? OR explain LIKE ?)"
        args += [f"%{kw.strip()}%", f"%{kw.strip()}%"]
    return {"ok": True, "quizzes": db.q(sql + " ORDER BY stage_id, id", args),
            "stages": db.q("SELECT id,name,question_count FROM stage_base ORDER BY id")}


def _quiz_fields(d: dict) -> tuple:
    q = (d.get("question") or "").strip()
    opts = [str(o).strip() for o in (d.get("options") or []) if str(o).strip()]
    return q, opts


@app.post("/api/parent/quizzes")
async def p_quiz_add(request: Request):
    parent(request)
    d = await body(request)
    q, opts = _quiz_fields(d)
    subj = d.get("subject", "")
    if not db.one("SELECT 1 FROM quiz_subject WHERE name=?", (subj,)):
        return {"ok": False, "msg": "请先选择有效的科目分支"}
    if not q or len(opts) < 2 or not (0 <= int(d.get("answer", 0)) < len(opts)):
        return {"ok": False, "msg": "请填题干、至少两个选项，并选好正确答案"}
    import json
    db.x("INSERT INTO quiz_bank(subject,difficulty,question,options_json,answer,explain,stage_id,enabled) "
         "VALUES(?,1,?,?,?,?,?,1)",
         (subj, q, json.dumps(opts, ensure_ascii=False), int(d.get("answer", 0)),
          d.get("explain", ""), int(d.get("stage_id", 0))))
    return {"ok": True, "msg": "题目已加入题库"}


@app.put("/api/parent/quizzes/{qid}")
async def p_quiz_update(request: Request, qid: int):
    parent(request)
    d = await body(request)
    r = db.one("SELECT * FROM quiz_bank WHERE id=?", (qid,))
    if not r:
        return {"ok": False, "msg": "题目不存在"}
    q, opts = _quiz_fields(d)
    if not q or len(opts) < 2 or not (0 <= int(d.get("answer", 0)) < len(opts)):
        return {"ok": False, "msg": "请填题干、至少两个选项，并选好正确答案"}
    import json
    # v1.7：修改题目不再提供启用状态下拉，未传 enabled 时保留原状态
    enabled = int(d.get("enabled", r["enabled"])) if "enabled" in d else r["enabled"]
    db.x("UPDATE quiz_bank SET question=?, options_json=?, answer=?, explain=?, stage_id=?, "
         "enabled=? WHERE id=?",
         (q, json.dumps(opts, ensure_ascii=False), int(d.get("answer", 0)), d.get("explain", ""),
          int(d.get("stage_id", r["stage_id"])), 1 if enabled else 0, qid))
    return {"ok": True, "msg": "题目已更新"}


@app.delete("/api/parent/quizzes/{qid}")
def p_quiz_del(request: Request, qid: int):
    parent(request)
    db.x("DELETE FROM quiz_bank WHERE id=?", (qid,))
    return {"ok": True, "msg": "题目已删除"}


QUIZ_HEADERS = ["科目", "题干", "选项A", "选项B", "选项C", "选项D", "正确答案", "解析"]


@app.get("/api/parent/quiz-template")
def p_quiz_template(request: Request):
    """下载 Excel 导入样例：科目列做下拉（也可手输），默认归属公共题池、无难度列。"""
    parent(request)
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.worksheet.datavalidation import DataValidation

    subjects = [r["name"] for r in db.q("SELECT name FROM quiz_subject ORDER BY sort, id")]
    wb = Workbook()
    ws = wb.active
    ws.title = "题库导入"
    ws.append(QUIZ_HEADERS)
    for c in ws[1]:
        c.font = Font(bold=True, color="2F6F63")
        c.fill = PatternFill("solid", fgColor="DFF2EC")
        c.alignment = Alignment(horizontal="center", vertical="center")
    ws.append(["数学", "7 + 8 = ?", "14", "15", "16", "17", "B", "示例行，导入前可删除"])
    ws.append(["语文", "「春眠不觉晓」的下一句是？", "处处闻啼鸟", "花落知多少", "夜来风雨声", "疑是地上霜", "A", "示例行，导入前可删除"])
    hs = wb.create_sheet("subjects")
    hs.sheet_state = "hidden"
    for i, name in enumerate(subjects, 1):
        hs.cell(i, 1, name)
    if subjects:
        # 下拉候选来自隐藏表；allow_blank + showErrorMessage=False 让用户仍可直接手输新科目，
        # showDropDown=False 在 OOXML 里表示「显示下拉箭头」
        dv = DataValidation(type="list", formula1=f"subjects!$A$1:$A${len(subjects)}",
                            allow_blank=True, showErrorMessage=False, showDropDown=False)
        ws.add_data_validation(dv)
        dv.add("A2:A1000")
    for col, w in zip("ABCDEFGH", (14, 44, 16, 16, 16, 16, 12, 30)):
        ws.column_dimensions[col].width = w
    ws.freeze_panes = "A2"
    buf = io.BytesIO()
    wb.save(buf)
    buf.seek(0)
    return StreamingResponse(
        buf, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={"Content-Disposition": 'attachment; filename="quiz_template.xlsx"',
                 "Cache-Control": "no-store"})


@app.post("/api/parent/quizzes/import")
async def p_quiz_import(request: Request, file: UploadFile = File(...)):
    """Excel / CSV 导入题库：默认全部进公共题池，新科目自动建分支。"""
    parent(request)
    raw = await file.read()
    if not raw:
        return {"ok": False, "msg": "文件是空的，请先按样例填写"}
    if len(raw) > 5 * 1024 * 1024:
        return {"ok": False, "msg": "文件不能超过 5MB"}
    fname = (file.filename or "").lower()
    rows: list[list[str]] = []
    if fname.endswith(".xlsx"):
        try:
            from openpyxl import load_workbook
            wb = load_workbook(io.BytesIO(raw), read_only=True, data_only=True)
            for row in wb.active.iter_rows(values_only=True):
                rows.append(["" if v is None else str(v).strip() for v in row])
            wb.close()
        except Exception as exc:
            return {"ok": False, "msg": f"Excel 读取失败：{exc}，请另存为 .xlsx 后重试"}
    elif fname.endswith(".csv"):
        try:
            text = raw.decode("utf-8-sig")
        except UnicodeDecodeError:
            text = raw.decode("gb18030", errors="ignore")
        rows = [[c.strip() for c in r] for r in csv.reader(io.StringIO(text))]
    else:
        return {"ok": False, "msg": "请上传 .xlsx 或 .csv 文件（可先点「下载样例」）"}
    if not rows:
        return {"ok": False, "msg": "表格里没有内容"}

    # 跳过表头、空行与样例提示行
    if rows and (rows[0][:2] == ["科目", "题干"] or "题干" in rows[0][:3]):
        rows = rows[1:]
    import json
    letters = ["A", "B", "C", "D"]
    added, skipped, bad = 0, 0, []
    new_subjects: list[str] = []
    for lineno, row in enumerate(rows, 2):
        row = (row + [""] * 8)[:8]
        subj, question = row[0], row[1]
        explain = row[7]
        if not subj and not question:
            continue
        if "示例行" in explain or "示例行" in question:
            continue
        if not subj or not question:
            bad.append(f"第 {lineno} 行：科目或题干为空")
            continue
        subj = subj[:12]
        if len(subj) > 12 or len(question) > 300:
            bad.append(f"第 {lineno} 行：科目或题干过长")
            continue
        filled = [(i, o) for i, o in enumerate(row[2:6]) if o]
        if len(filled) < 2:
            bad.append(f"第 {lineno} 行：至少需要两个选项")
            continue
        ans_raw = row[6].strip().upper()
        if ans_raw in letters:
            ans_orig = letters.index(ans_raw)
        elif ans_raw.isdigit() and 1 <= int(ans_raw) <= 4:
            ans_orig = int(ans_raw) - 1
        else:
            bad.append(f"第 {lineno} 行：正确答案请填 A/B/C/D")
            continue
        pos = {orig: idx for idx, (orig, _) in enumerate(filled)}
        if ans_orig not in pos:
            bad.append(f"第 {lineno} 行：正确答案指向了空白选项")
            continue
        if subj not in new_subjects and not db.one("SELECT 1 FROM quiz_subject WHERE name=?", (subj,)):
            sort = db.val("SELECT COALESCE(MAX(sort),0)+1 FROM quiz_subject", (), 1)
            db.x("INSERT INTO quiz_subject(name,sort,is_default) VALUES(?,?,0)", (subj, sort))
            new_subjects.append(subj)
        cur = db.x("INSERT INTO quiz_bank(subject,difficulty,question,options_json,answer,explain,stage_id,enabled) "
                   "SELECT ?,1,?,?,?,?,0,1 WHERE NOT EXISTS(SELECT 1 FROM quiz_bank WHERE question=? AND subject=?)",
                   (subj, question, json.dumps([o for _, o in filled], ensure_ascii=False),
                    pos[ans_orig], explain[:200], question, subj))
        if cur.rowcount:
            added += 1
        else:
            skipped += 1
        if added + skipped + len(bad) >= 2000:
            bad.append("一次最多导入 2000 行，其余请分批导入")
            break
    return {"ok": True, "added": added, "skipped": skipped, "new_subjects": new_subjects,
            "errors": bad[:10],
            "msg": f"导入完成：新增 {added} 题，跳过重复 {skipped} 题"
                   + (f"，新建科目分支 {'、'.join(new_subjects)}" if new_subjects else "")
                   + (f"，{len(bad)} 行未导入" if bad else "")}


@app.get("/api/parent/config")
def p_config(request: Request):
    parent(request)
    return {"ok": True, "config": db.q("SELECT * FROM sys_config ORDER BY cfg_key")}


@app.post("/api/parent/config")
async def p_config_set(request: Request):
    parent(request)
    d = await body(request)
    k, v = d.get("key", ""), str(d.get("value", "")).strip()
    if not k or not db.one("SELECT 1 FROM sys_config WHERE cfg_key=?", (k,)):
        return {"ok": False, "msg": "没有这个配置项"}
    if not v:
        return {"ok": False, "msg": "值不能为空"}
    db.x("UPDATE sys_config SET cfg_value=? WHERE cfg_key=?", (v, k))
    return {"ok": True, "msg": "已保存"}


@app.get("/api/parent/students")
def p_students(request: Request):
    return {"ok": True, "students": students.students_of(parent(request))}


@app.get("/api/parent/tokens")
def p_tokens(request: Request):
    pid = parent(request)
    rows = db.q("SELECT d.*, s.name AS student_name FROM device_token d "
                "LEFT JOIN student_user s ON d.role='kid' AND s.id=d.ref_id "
                "WHERE d.role='parent' OR s.parent_id=? ORDER BY d.rowid", (pid,))
    return {"ok": True, "tokens": rows, "students": students.students_of(pid),
            "base": request.base_url._url.rstrip("/")}


@app.post("/api/parent/tokens")
async def p_token_add(request: Request):
    pid = parent(request)
    d = await body(request)
    role = d.get("role", "kid")
    label = (d.get("label") or "新设备").strip()[:20] or "新设备"
    name, pin = "", ""
    if role == "kid":
        # 每个孩子链接 = 一份全新的独立档案，不再共用第一个孩子的数据
        name = (d.get("student_name") or label).strip()[:12] or "新小朋友"
        pin = (d.get("pin") or "1234").strip()[:12] or "1234"
        ref = students.create_student(pid, name, pin)
        msg = f"孩子「{name}」的独立档案已建好，链接已生成"
    else:
        ref = pid
        msg = "新链接已生成"
    tk = ("kid_" if role == "kid" else "par_") + secrets.token_urlsafe(18)
    db.x("INSERT INTO device_token(token,role,ref_id,label,is_fixed) VALUES(?,?,?,?,0)",
         (tk, role, ref, label))
    return {"ok": True, "token": tk, "student_id": ref, "student_name": name,
            "pin": pin, "msg": msg}


def _token_owned(pid: int, r: dict | None) -> bool:
    return bool(r) and ((r["role"] == "parent" and r["ref_id"] == pid)
                        or (r["role"] == "kid" and students.owned(pid, r["ref_id"])))


@app.post("/api/parent/tokens/{token}/toggle")
def p_token_toggle(request: Request, token: str):
    pid = parent(request)
    r = db.one("SELECT * FROM device_token WHERE token=?", (token,))
    if not _token_owned(pid, r):
        return {"ok": False, "msg": "链接不存在或不属于你"}
    if r["is_fixed"]:
        return {"ok": False, "msg": "固定链接不能停用或启用"}
    db.x("UPDATE device_token SET enabled=1-enabled WHERE token=?", (token,))
    return {"ok": True, "msg": "已启用" if not r["enabled"] else "已停用"}


@app.delete("/api/parent/tokens/{token}")
def p_token_del(request: Request, token: str):
    """物理删除新签发的链接；固定链接受保护。"""
    pid = parent(request)
    r = db.one("SELECT * FROM device_token WHERE token=?", (token,))
    if not _token_owned(pid, r):
        return {"ok": False, "msg": "链接不存在或不属于你"}
    if r["is_fixed"]:
        return {"ok": False, "msg": "固定链接不能删除"}
    db.x("DELETE FROM device_token WHERE token=?", (token,))
    return {"ok": True, "msg": "链接已删除"}


@app.post("/api/parent/password")
async def p_password(request: Request):
    pid = parent(request)
    d = await body(request)
    p = db.one("SELECT * FROM parent_user WHERE id=?", (pid,))
    if not auth.verify_pw(d.get("old", ""), p["password_hash"]):
        return {"ok": False, "msg": "原密码不对"}
    if len(d.get("new", "")) < 6:
        return {"ok": False, "msg": "新密码至少 6 位"}
    db.x("UPDATE parent_user SET password_hash=? WHERE id=?", (auth.hash_pw(d["new"]), pid))
    return {"ok": True, "msg": "密码已修改"}


@app.get("/api/parent/report")
def p_report(request: Request, sid: int = 0):
    pid = parent(request)
    if sid and not students.owned(pid, sid):
        sid = 0
    return {"ok": True, "report": game.parent_report(pid, sid or None)}


@app.get("/api/parent/child-records")
def p_child_records(request: Request, sid: int = 0, kind: str = "checkins", page: int = 1, size: int = 10):
    """单个孩子的打卡/闯关分页记录，按提交时间倒序（家长端数据查看内联面板）。"""
    pid = parent(request)
    if not sid or not students.owned(pid, sid):
        return {"ok": False, "msg": "找不到这个孩子"}
    return {"ok": True, "records": game.child_records(sid, kind, page, size)}


# ---- v1.6 数据查看只读保护：不提供删除打卡记录 / 闯关记录，显式拒绝删除请求 ----
@app.delete("/api/parent/checkins")
@app.delete("/api/parent/checkins/{rid}")
def p_checkin_del_blocked(request: Request, rid: int = 0):
    parent(request)
    return JSONResponse(status_code=403, content={"ok": False, "msg": "数据查看为只读，不支持删除打卡记录"})


@app.delete("/api/parent/attempts")
@app.delete("/api/parent/attempts/{aid}")
def p_attempt_del_blocked(request: Request, aid: int = 0):
    parent(request)
    return JSONResponse(status_code=403, content={"ok": False, "msg": "数据查看为只读，不支持删除闯关记录"})


# ---------------------------------------------------------------- 静态页面（放在最后，避免抢占 /api）
app.mount("/assets", StaticFiles(directory=str(ASSETS_DIR)), name="assets")


@app.get("/")
def page_index():
    return FileResponse(str(WEB_DIR / "index.html"))


@app.get("/parent")
def page_parent():
    return FileResponse(str(WEB_DIR / "parent.html"))


@app.get("/guide")
def page_guide():
    return FileResponse(str(WEB_DIR / "guide.html"))


@app.get("/manifest.json")
def manifest():
    return FileResponse(str(WEB_DIR / "manifest.json"))


for f in ("style.css", "app.js", "parent.js", "icon-192.png", "icon-512.png"):
    def _make(name=f):
        def _h():
            return FileResponse(str(WEB_DIR / name))
        return _h
    app.add_api_route("/" + f, _make(), methods=["GET"])
