-- 快乐每一天 · 作业能量站 —— 数据库表结构（SQLite 3，纯标准 SQL，无外部依赖）
-- 由 scripts/init_db.py 执行；可重复执行（CREATE TABLE IF NOT EXISTS）
-- 设计分层：
--   A 配置 / 静态数据表：游戏世界观，随代码分发，init_db 时全量写入
--   B 账号与设备表：家庭自用，种子账号
--   C 动态业务表：孩子产生的数据，备份时唯一需要保护的部分

-- ============================================================ A. 配置与静态数据
CREATE TABLE IF NOT EXISTS sys_config (
    cfg_key     TEXT PRIMARY KEY,
    cfg_value   TEXT NOT NULL,
    memo        TEXT
);

-- 24 只原创欢乐苗精灵
CREATE TABLE IF NOT EXISTS sprout_species (
    id            INTEGER PRIMARY KEY,
    name          TEXT NOT NULL,
    theme         TEXT NOT NULL,
    rarity        INTEGER NOT NULL DEFAULT 1,  -- 1~5 星
    element       TEXT NOT NULL,               -- 原创属性：叶/水/光/云/风/星
    icon          TEXT NOT NULL,               -- /assets/sprites/01.png
    intro         TEXT NOT NULL,               -- 原创文案
    gacha_weight  INTEGER NOT NULL DEFAULT 100,
    feed_cost     INTEGER NOT NULL DEFAULT 20   -- 每次投喂消耗的学能
);

-- 8 座原创岛屿建筑
CREATE TABLE IF NOT EXISTS building_base (
    id         INTEGER PRIMARY KEY,
    name       TEXT NOT NULL,
    icon       TEXT NOT NULL,
    intro      TEXT NOT NULL,
    cost       INTEGER NOT NULL,       -- 解锁所需学能
    need_stage INTEGER NOT NULL DEFAULT 0,  -- 需要先通关第几关（0=不限）
    sort       INTEGER NOT NULL DEFAULT 0
);

-- 8 关云梯闯关
CREATE TABLE IF NOT EXISTS stage_base (
    id             INTEGER PRIMARY KEY,
    name           TEXT NOT NULL,
    theme          TEXT NOT NULL,
    icon           TEXT NOT NULL,      -- /assets/icons/xxx.svg
    question_count INTEGER NOT NULL,
    pass_score     INTEGER NOT NULL,
    reward_dust    INTEGER NOT NULL,  -- 首通奖励快乐值
    intro          TEXT NOT NULL,
    sort           INTEGER NOT NULL DEFAULT 0
);

-- 题库科目分支（家长端左侧类目，可自行增删；删除分支会连带删除该分支题目）
-- 默认分支：语文 / 数学 / 英语；init_db 会自动为已有题库中出现的其他科目补建分支
CREATE TABLE IF NOT EXISTS quiz_subject (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    name        TEXT NOT NULL UNIQUE,
    sort        INTEGER NOT NULL DEFAULT 0,
    is_default  INTEGER NOT NULL DEFAULT 0,   -- 1=内置默认分支
    create_time TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- 原创题库（年级适配，家长可增删改）
CREATE TABLE IF NOT EXISTS quiz_bank (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    subject      TEXT NOT NULL,       -- 数学/语文/科学/常识/英语
    difficulty   INTEGER NOT NULL DEFAULT 1,
    question     TEXT NOT NULL,
    options_json TEXT NOT NULL,       -- ["A","B","C","D"]
    answer       INTEGER NOT NULL,    -- 正确选项下标 0~3
    explain      TEXT,
    stage_id     INTEGER NOT NULL DEFAULT 0,  -- 0=公共题池
    enabled      INTEGER NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS item_base (
    id       INTEGER PRIMARY KEY,
    item_key TEXT NOT NULL UNIQUE,
    name     TEXT NOT NULL,
    icon     TEXT NOT NULL,
    intro    TEXT NOT NULL,
    price    INTEGER NOT NULL,       -- 快乐值价格
    effect   TEXT NOT NULL           -- 效果说明（前端展示用）
);

CREATE TABLE IF NOT EXISTS badge_base (
    id         INTEGER PRIMARY KEY,
    badge_key  TEXT NOT NULL UNIQUE,
    name       TEXT NOT NULL,
    icon       TEXT NOT NULL,
    intro      TEXT NOT NULL,
    cond_type  TEXT NOT NULL,        -- streak/species/stage/building/checkin
    cond_value INTEGER NOT NULL
);

-- ============================================================ B. 账号与设备
CREATE TABLE IF NOT EXISTS parent_user (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    phone         TEXT NOT NULL UNIQUE,
    password_hash TEXT NOT NULL,
    family_name   TEXT NOT NULL DEFAULT '我们家',
    create_time   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS student_user (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id   INTEGER NOT NULL,
    name        TEXT NOT NULL,
    pin_hash    TEXT NOT NULL,
    star_energy INTEGER NOT NULL DEFAULT 0,   -- 学能：唯一来自家长审批通过的打卡
    stardust    INTEGER NOT NULL DEFAULT 0,   -- 快乐值：来自闯关/收获/连击，用于买道具
    total_star  INTEGER NOT NULL DEFAULT 0,   -- 累计获得学能（成就用）
    create_time TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    FOREIGN KEY(parent_id) REFERENCES parent_user(id)
);

CREATE TABLE IF NOT EXISTS device_token (
    token       TEXT PRIMARY KEY,
    role        TEXT NOT NULL,        -- kid|parent
    ref_id      INTEGER NOT NULL,
    label       TEXT NOT NULL,
    enabled     INTEGER NOT NULL DEFAULT 1,
    is_fixed    INTEGER NOT NULL DEFAULT 0,  -- 1=建库时签发的固定链接，不可启停/删除
    create_time TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS task_template (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    parent_id    INTEGER NOT NULL,
    task_name    TEXT NOT NULL,
    icon         TEXT NOT NULL DEFAULT 'book-cover',
    category     TEXT NOT NULL DEFAULT 'study',   -- study|life
    enabled      INTEGER NOT NULL DEFAULT 1,
    weekend_only INTEGER NOT NULL DEFAULT 0,
    sort         INTEGER NOT NULL DEFAULT 0
);

-- ============================================================ C. 动态业务数据
-- 每日一条打卡：1待审 2通过 3扣减通过 4驳回
CREATE TABLE IF NOT EXISTS checkin_record (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    INTEGER NOT NULL,
    task_date     TEXT NOT NULL,
    item_json     TEXT NOT NULL,
    status        INTEGER NOT NULL DEFAULT 1,
    submit_time   TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    approve_time  TEXT,
    quick_win     INTEGER NOT NULL DEFAULT 0,
    is_streak_day INTEGER NOT NULL DEFAULT 0,
    base_star     INTEGER NOT NULL DEFAULT 0,
    quick_star    INTEGER NOT NULL DEFAULT 0,
    penalty       INTEGER NOT NULL DEFAULT 0,
    streak_bonus  INTEGER NOT NULL DEFAULT 0,
    carry_in      INTEGER NOT NULL DEFAULT 0,
    carry_out     INTEGER NOT NULL DEFAULT 0,
    star_final    INTEGER NOT NULL DEFAULT 0,
    dust_final    INTEGER NOT NULL DEFAULT 0,
    approver_note TEXT,
    UNIQUE(student_id, task_date)
);

CREATE TABLE IF NOT EXISTS star_log (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id    INTEGER NOT NULL,
    delta         INTEGER NOT NULL,
    reason        TEXT NOT NULL,       -- checkin/deduct/reject/carry/gacha/build/feed/shop/stage/garden
    ref_id        INTEGER,
    balance_after INTEGER NOT NULL,
    create_time   TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS streak_state (
    student_id         INTEGER PRIMARY KEY,
    current_days       INTEGER NOT NULL DEFAULT 0,
    best_days          INTEGER NOT NULL DEFAULT 0,
    last_approved_date TEXT,
    pending_star       INTEGER NOT NULL DEFAULT 0   -- 超每日上限、顺延次日发放
);

CREATE TABLE IF NOT EXISTS inventory (
    student_id INTEGER NOT NULL,
    item_key   TEXT NOT NULL,
    qty        INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY(student_id, item_key)
);

CREATE TABLE IF NOT EXISTS student_sprout (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL,
    species_id  INTEGER NOT NULL,
    level       INTEGER NOT NULL DEFAULT 1,
    star_level  INTEGER NOT NULL DEFAULT 1,
    total_exp   INTEGER NOT NULL DEFAULT 0,
    nickname    TEXT,
    obtained_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    is_team     INTEGER NOT NULL DEFAULT 0
);

CREATE TABLE IF NOT EXISTS gacha_log (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL,
    species_id  INTEGER NOT NULL,
    is_new      INTEGER NOT NULL DEFAULT 0,
    cost        INTEGER NOT NULL,
    create_time TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

-- 欢乐苗圃格子：种下初始经验 0，浇水/施肥涨经验，满 garden_harvest_exp 可收获
-- growth 0~4 由 exp 折算（种子/嫩芽/小叶/花苞/星果），保留以兼容旧库
CREATE TABLE IF NOT EXISTS garden_plot (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL,
    plot_no     INTEGER NOT NULL,
    species_id  INTEGER,
    planted_at  TEXT,
    water_date  TEXT,
    growth      INTEGER NOT NULL DEFAULT 0,
    exp         INTEGER NOT NULL DEFAULT 0,
    UNIQUE(student_id, plot_no)
);

-- 家长批量扣减明细：一条扣减弹窗可提交多条任务扣分，汇总视图详情逐条展示
CREATE TABLE IF NOT EXISTS checkin_deduction (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL,
    checkin_id  INTEGER NOT NULL,
    task_id     INTEGER,
    task_name   TEXT NOT NULL,
    penalty     INTEGER NOT NULL,
    note        TEXT,
    create_time TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS student_building (
    student_id  INTEGER NOT NULL,
    building_id INTEGER NOT NULL,
    unlocked_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    PRIMARY KEY(student_id, building_id)
);

CREATE TABLE IF NOT EXISTS stage_progress (
    student_id  INTEGER NOT NULL,
    stage_id    INTEGER NOT NULL,
    best_score  INTEGER NOT NULL DEFAULT 0,
    stars       INTEGER NOT NULL DEFAULT 0,  -- 0~3
    cleared     INTEGER NOT NULL DEFAULT 0,
    play_count  INTEGER NOT NULL DEFAULT 0,
    last_play   TEXT,
    PRIMARY KEY(student_id, stage_id)
);

CREATE TABLE IF NOT EXISTS quiz_attempt (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL,
    stage_id    INTEGER NOT NULL,
    score       INTEGER NOT NULL,
    total       INTEGER NOT NULL,
    detail_json TEXT,
    create_time TEXT NOT NULL DEFAULT (datetime('now','localtime'))
);

CREATE TABLE IF NOT EXISTS badge_earned (
    student_id INTEGER NOT NULL,
    badge_id   INTEGER NOT NULL,
    earned_at  TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    PRIMARY KEY(student_id, badge_id)
);

-- 常用索引
CREATE INDEX IF NOT EXISTS idx_checkin_student_date ON checkin_record(student_id, task_date);
CREATE INDEX IF NOT EXISTS idx_starlog_student ON star_log(student_id, id);
CREATE INDEX IF NOT EXISTS idx_sprout_student ON student_sprout(student_id);
CREATE INDEX IF NOT EXISTS idx_quiz_stage ON quiz_bank(stage_id, enabled);
CREATE INDEX IF NOT EXISTS idx_quiz_subject ON quiz_bank(subject, stage_id);
CREATE INDEX IF NOT EXISTS idx_deduction_checkin ON checkin_deduction(checkin_id);
CREATE INDEX IF NOT EXISTS idx_attempt_student ON quiz_attempt(student_id, id);
