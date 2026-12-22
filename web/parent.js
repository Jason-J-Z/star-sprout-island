/* 快乐每一天 · 家长端（原生 JS） v1.1 */
'use strict';
const qs = new URLSearchParams(location.search);
let TOKEN = qs.get('k') || localStorage.getItem('ss_parent_token') || '';
if (TOKEN) localStorage.setItem('ss_parent_token', TOKEN);

let G = null, TAB = 'review', cache = { reviewStatus: 0, reviewPage: 1, childSel: null }, toastT = null;
const TABS = [
  { k: 'review', n: '审核打卡', i: 'checklist' },
  { k: 'tasks', n: '任务菜单', i: 'pencil' },
  { k: 'quizzes', n: '题库管理', i: 'open-book' },
  { k: 'tokens', n: '设备链接', i: 'key' },
  { k: 'config', n: '规则设置', i: 'gears' },
  { k: 'report', n: '数据查看', i: 'abacus' },
];
const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ic = (n, cls = '') => `<img class="${cls}" src="/assets/icons/color/tint_${n}.svg" alt="">`;

async function api(path, data, method) {
  const opt = { method: method || (data === undefined ? 'GET' : 'POST'), cache: 'no-store',
                headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' } };
  if (data !== undefined) opt.body = JSON.stringify(data);
  const r = await fetch(path, opt);
  if (r.status === 401) { showLogin('链接失效或还没登录'); return { ok: false, msg: '需要登录' }; }
  return r.json();
}
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 2600);
}
/* v1.6 全局忙碌锁：创建链接 / 导入题库未完成前，禁止关闭弹窗或操作其他功能 */
let BUSY = false;
function lockModal(tipHtml) {
  BUSY = true;
  const m = $('#modal'); if (!m) return;
  m.classList.add('is-busy');
  m.setAttribute('aria-busy', 'true');
  m.querySelectorAll('button, input, select, textarea, a').forEach(x => {
    x.dataset.wasDisabled = x.disabled ? '1' : '0';
    if ('disabled' in x) x.disabled = true;
    x.setAttribute('aria-disabled', 'true');
  });
  const tip = $('#modalBusyTip');
  if (tip) { tip.innerHTML = tipHtml || ''; tip.hidden = !tipHtml; }
}
function unlockModal() {
  BUSY = false;
  const m = $('#modal'); if (!m) return;
  m.classList.remove('is-busy');
  m.removeAttribute('aria-busy');
  m.querySelectorAll('[data-was-disabled]').forEach(x => {
    if ('disabled' in x) x.disabled = x.dataset.wasDisabled === '1';
    x.removeAttribute('aria-disabled');
    delete x.dataset.wasDisabled;
  });
  const tip = $('#modalBusyTip');
  if (tip) { tip.hidden = true; tip.innerHTML = ''; }
}
function modal(html) { $('#modal').innerHTML = html; $('#mask').classList.add('show'); }
function closeModal() { if (BUSY) return; $('#mask').classList.remove('show'); }
function head(t) { return `<button class="close" data-act="close">×</button><h2>${esc(t)}</h2>`; }
function foot(okText, act, extra = '', cls = '') {
  return `<div class="modal-foot"><button class="btn ghost" data-act="close">取消</button>
    <button class="btn ${cls}" data-act="${act}" ${extra}>${esc(okText)}</button></div>`;
}
function confirmModal(title, text, act, extra = '') {
  modal(head(title) + `<p class="sub">${esc(text)}</p>` + foot('确认删除', act, extra, 'warn'));
}
function pager(page, pages, total, act, extra = '') {
  const p = Math.max(1, +page || 1), t = Math.max(1, +pages || 1);
  const nums = [];
  for (let n = 1; n <= t; n++) {
    if (n === 1 || n === t || Math.abs(n - p) <= 1) nums.push(n);
    else if (nums[nums.length - 1] !== '…') nums.push('…');
  }
  return `<div class="pager"><span class="sub">共 ${total} 条 · 第 ${p}/${t} 页（按提交时间倒序）</span>
    <div class="row" style="gap:5px">
      <button class="btn xs ghost" data-act="${act}" data-p="${Math.max(1, p - 1)}" ${extra} ${p <= 1 ? 'disabled' : ''}>上一页</button>
      ${nums.map(n => n === '…' ? '<span class="sub">…</span>' :
        `<button class="btn xs ${n === p ? '' : 'ghost'}" data-act="${act}" data-p="${n}" ${extra}>${n}</button>`).join('')}
      <button class="btn xs ghost" data-act="${act}" data-p="${Math.min(t, p + 1)}" ${extra} ${p >= t ? 'disabled' : ''}>下一页</button>
    </div></div>`;
}
function quizTemplateUrl() {
  return '/api/parent/quiz-template?k=' + encodeURIComponent(TOKEN || '');
}

function showLogin(msg) {
  $('#view').innerHTML = `<div class="card" style="max-width:420px;margin:40px auto">
    <h2>家长登录 🔑</h2><p class="sub">${esc(msg || '用账号密码登录，或直接用免登录链接打开本页面')}</p>
    <label class="f">账号（手机号）</label><input class="f" id="lgPhone" value="13800000000">
    <label class="f">密码</label><input class="f" id="lgPwd" type="password" placeholder="初始密码 admin123">
    <div style="margin-top:16px"><button class="btn wide" data-act="login">登录</button></div>
    <p class="sub" style="margin-top:14px">初始账号：13800000000 / admin123。登录后请立刻到「规则设置」修改密码。</p>
  </div>`;
  $('#tabs').innerHTML = '';
}

async function boot() {
  const r = await api('/api/bootstrap' + (cache.sid ? '?sid=' + cache.sid : ''));
  if (!r.ok) return;
  G = r;
  if (r.students) cache.students = r.students;
  if (cache.sid == null) cache.sid = r.selected_sid || 0;
  render();
}
function render() {
  if (!G) return;
  const kids = cache.students || G.students || [];
  const bar = $('#kidbar');
  if (bar) bar.innerHTML = `<span class="lab">查看孩子</span>
    <select class="f" id="kidSwitch">
      <option value="0" ${!cache.sid ? 'selected' : ''}>全部孩子（汇总）</option>
      ${kids.map(k => `<option value="${k.id}" ${cache.sid === k.id ? 'selected' : ''}>${esc(k.name)}</option>`).join('')}
    </select>
    ${cache.sid ? `<span class="tag green">当前：${esc((kids.find(k => k.id === cache.sid) || {}).name || '孩子')}</span>` : '<span class="tag">汇总视图</span>'}`;
  $('#tabs').innerHTML = TABS.map(t =>
    `<button class="tab ${TAB === t.k ? 'on' : ''}" data-act="tab" data-k="${t.k}">${ic(t.i)}${t.n}</button>`).join('');
  const fn = { review: viewReview, tasks: viewTasks, quizzes: viewQuizzes,
               tokens: viewTokens, config: viewConfig, report: viewReport }[TAB];
  $('#view').innerHTML = fn ? fn() : '';
}

/* ---------------------------------------------------- 审核 */
const parseItems = (s) => { try { return JSON.parse(s || '[]'); } catch (e) { return []; } };
const STATUS_TAG = { 1: '<span class="tag sun">待审核</span>', 2: '<span class="tag green">已通过</span>',
                     3: '<span class="tag r2">扣减通过</span>', 4: '<span class="tag gray">已驳回</span>' };

function viewReview() {
  const rows = cache.checkins || [];
  const pending = cache.pendingCount || 0;
  const st = cache.reviewStatus || 0;
  const remind = pending
    ? `<div class="remind" data-act="reviewpending" role="button" tabindex="0">🔔 有 <b>${pending}</b> 条打卡还没审核，点这里查看未审核数据并处理</div>`
    : `<div class="remind done">✅ 目前没有待审核的打卡</div>`;
  return `<div class="card"><h2>审核打卡 ✅</h2>
    <p class="sub">孩子提交后只有你批准才会发放学能。提交与审核时间均精确到秒；「扣减」可按勾选的任务逐条扣分并写备注，总和不得超过每日打卡定额上限；「驳回」需写明缘由。每页显示最新 10 条，按提交时间倒序分页。</p>
    ${remind}
    <div class="row"><button class="btn sm ${st === 1 ? '' : 'ghost'}" data-act="load" data-what="checkins" data-status="1">只看待审</button>
      <button class="btn sm ${st === 0 ? '' : 'ghost'}" data-act="load" data-what="checkins" data-status="0">看全部</button></div>
    <div style="margin-top:14px">${rows.length ? rows.map(r => {
      const items = parseItems(r.item_json);
      return `<div class="qbox"><div class="spread"><b>${esc(r.task_date)}　${STATUS_TAG[r.status]}</b>
        <div class="row" style="gap:5px"><span class="tag r2">${esc(r.student_name || '')}</span>
        <span class="tag ${r.quick_win ? 'green' : 'gray'}">${r.quick_win ? '快手提交' : '普通提交'}</span></div></div>
        <p class="sub" style="margin:8px 0">提交：${esc(r.submit_time || '')}　|　审核：${esc(r.approve_time || '待审核')}</p>
        <p class="sub" style="margin:8px 0">勾选：${items.length ? items.map(x => esc(x.name)).join('、') : '（未勾选任何项）'}</p>
        ${r.status === 1 ? `<div class="row">
          <button class="btn sm" data-act="approve" data-id="${r.id}" data-mode="pass">通过</button>
          <button class="btn sm ghost" data-act="deductopen" data-id="${r.id}">扣减</button>
          <button class="btn sm warn" data-act="rejectopen" data-id="${r.id}">驳回</button></div>`
        : `<div class="row"><span class="tag">发放 ${r.star_final} 学能</span><span class="tag r2">快乐值 ${r.dust_final}</span>
           ${r.carry_out ? `<span class="tag gray">顺延 ${r.carry_out}</span>` : ''}
           <span class="sub" style="margin:0">${esc(r.approver_note || '')}</span></div>`}
      </div>`;
    }).join('') : (st === 1 ? '<div class="empty">没有待审核的打卡</div>' : '<div class="empty">还没有打卡记录</div>')}</div>
    ${pager(cache.reviewPage, cache.reviewPages, cache.reviewTotal || 0, 'reviewpage')}
  </div>`;
}

function modalReject(id) {
  modal(head('驳回打卡') + `<p class="sub">请写明驳回缘由，孩子能在打卡记录里看到这条备注。驳回后本次不发学能，连击也会中断。</p>
    <label class="f">驳回缘由（必填）</label>
    <textarea class="f" id="rjNote" rows="3" maxlength="200" placeholder="例如：数学作业第 3 题还没订正，请完成后重新打卡"></textarea>
    ` + foot('确认驳回', 'rejectdo', `data-id="${id}"`, 'warn'));
}

function openDeductModal(id) {
  const r = (cache.checkins || []).find(x => x.id === id);
  if (!r) return toast('找不到这条打卡');
  const items = parseItems(r.item_json);
  if (!items.length) return toast('这条打卡没有勾选任务，无法按任务扣分');
  cache.deduct = { id, items, opts: r.deduct_options || [2, 5, 10, 20],
                   cap: r.daily_base_star || 120,
                   rows: [{ task_id: items[0].id, penalty: 2, note: '' }] };
  modal(head('批量扣减') + `<p class="sub">按孩子勾选提交的任务逐条扣分，已选任务不可重复，可添加多条；每条可选 2 / 5 / 10 / 20 分并填写扣分事由。<b>扣分总和须低于每日打卡定额上限 ${cache.deduct.cap} 学能</b>。</p>
    <div id="deductRows"></div>
    <div class="row" style="margin-top:10px">
      <button class="btn sm ghost" data-act="deductadd">＋ 添加一条</button>
      <span id="deductTotal" class="tag"></span>
    </div>
    <div class="modal-foot"><button class="btn ghost" data-act="close">取消</button>
      <button class="btn" data-act="deductdo" data-id="${id}">提交</button></div>`);
  drawDeductRows();
}
function drawDeductRows() {
  const d = cache.deduct, el = $('#deductRows');
  if (!d || !el) return;
  const used = new Set(d.rows.map(r => +r.task_id));
  el.innerHTML = d.rows.map((r, idx) => {
    const opts = d.items.filter(it => it.id === +r.task_id || !used.has(it.id));
    return `<div class="deduct-row" data-i="${idx}">
      <select class="f" data-f="task">${opts.map(it =>
        `<option value="${it.id}" ${+r.task_id === it.id ? 'selected' : ''}>${esc(it.name)}</option>`).join('')}</select>
      <select class="f" data-f="penalty">${d.opts.map(v =>
        `<option value="${v}" ${+r.penalty === v ? 'selected' : ''}>扣 ${v} 分</option>`).join('')}</select>
      <input class="f" data-f="note" placeholder="扣分事由（可选）" value="${esc(r.note || '')}" maxlength="120">
      ${d.rows.length > 1 ? `<button class="btn xs warn" data-act="deductdel" data-i="${idx}">删除</button>` : ''}
    </div>`;
  }).join('');
  updateDeductTotal();
}
function updateDeductTotal() {
  const d = cache.deduct; if (!d) return 0;
  const total = d.rows.reduce((sum, r) => sum + (+r.penalty || 0), 0);
  const el = $('#deductTotal');
  if (el) { el.textContent = `扣分合计 ${total} / 上限 ${d.cap} 学能`; el.className = 'tag ' + (total >= d.cap ? 'r2' : 'green'); }
  return total;
}

/* ---------------------------------------------------- 任务菜单（v1.1 纵向 + 弹窗） */
function viewTasks() {
  const rows = cache.tasks || G.tasks || [];
  const shown = rows.slice(0, 10);
  return `<div class="card"><h2>任务菜单 📝</h2>
    <p class="sub">这是孩子每天看到的「菜单板」，最多 10 项。点行内「停用 / 启用」按钮控制是否展示，点「添加任务」在弹窗里选图标。任务没有单项定额，勾几项都不影响当天学能。</p>
    <div class="panel-head">
      <button class="btn sm" data-act="taskaddopen">＋ 添加任务</button>
      <span class="sub">共 ${rows.length} / 10 项${rows.length > 10 ? '（多出部分向下滚动查看）' : ''}</span>
    </div>
    <div class="vlist">${shown.length ? shown.map(t => `<div class="vrow ${t.enabled ? '' : 'off'}">
      ${ic(t.icon, 'ic')}
      <div class="vinfo"><b>${esc(t.task_name)}</b>
        <div class="row" style="margin-top:4px;gap:5px">
          <span class="tag ${t.category === 'life' ? 'r2' : ''}">${t.category === 'life' ? '生活' : '学习'}</span>
          ${t.weekend_only ? '<span class="tag gray">仅周末</span>' : ''}
          <span class="tag ${t.enabled ? 'green' : 'gray'}">${t.enabled ? '启用' : '停用'}</span>
          <span class="tag gray">${esc(t.icon)}</span></div></div>
      <button class="btn xs ghost" data-act="tasktoggle" data-id="${t.id}">${t.enabled ? '停用' : '启用'}</button>
      <button class="btn sm warn" data-act="taskdelask" data-id="${t.id}">删除</button>
    </div>`).join('') : '<div class="empty">还没有任务，点左上角「添加任务」吧</div>'}</div>
  </div>`;
}
function modalTaskAdd() {
  const icons = cache.icons || [];
  modal(head('添加任务') + `<p class="sub">图标来自 <code>assets/icons</code> 文件夹，下拉可看到全部 ${icons.length} 个。</p>
    <label class="f">任务名称</label><input class="f" id="ntName" placeholder="例如：练字 10 分钟">
    <div class="grid g2">
      <div><label class="f">分类</label><select class="f" id="ntCat"><option value="study">学习</option><option value="life">生活</option></select></div>
      <div><label class="f">仅周末出现</label><select class="f" id="ntWeekend"><option value="0">否</option><option value="1">是</option></select></div>
    </div>
    <label class="f">图标名（assets/icons 下的文件名）</label>
    <select class="f" id="ntIcon">${icons.map(n => `<option value="${esc(n)}">${esc(n)}</option>`).join('')}</select>
    <div class="icon-preview" id="iconPreview">${icons.length ? ic(icons[0]) : ''}<span>图标预览</span></div>
    ` + foot('添加', 'taskadd'));
}

/* ---------------------------------------------------- 题库管理（v1.1 科目分支） */
function viewQuizzes() {
  const rows = cache.quizzes || [];
  const stages = cache.stages || [];
  const subjects = cache.subjects || [];
  const f = cache.quizFilter || {};
  const active = cache.activeSubject || '';
  return `<div class="card"><h2>题库管理 📚</h2>
    <p class="sub">左侧按科目分支管理题库，可以自己加分支；右侧是该分支的题目，可搜索、修改、删除。删除分支会连带删除该分支全部题目。</p>
    <div class="searchbar">
      <input class="f" id="qKw" placeholder="搜索题干或解析关键字" value="${esc(f.kw || '')}">
      <select class="f" id="qSubject"><option value="">全部科目</option>
        ${subjects.map(s => `<option value="${esc(s.name)}" ${f.subject === s.name ? 'selected' : ''}>${esc(s.name)}</option>`).join('')}</select>
      <select class="f" id="qStage"><option value="">全部关卡</option><option value="0" ${String(f.stage_id) === '0' ? 'selected' : ''}>公共题池</option>
        ${stages.map(s => `<option value="${s.id}" ${String(f.stage_id) === String(s.id) ? 'selected' : ''}>第 ${s.id} 关 ${esc(s.name)}</option>`).join('')}</select>
      <button class="btn sm" data-act="quizsearch">搜索</button>
      <button class="btn sm ghost" data-act="quizreset">重置</button>
    </div>
    <div class="branch-wrap">
      <div class="branch-left">
        <div class="panel-head"><button class="btn sm" data-act="subjectaddopen">＋ 添加分支</button>
          <button class="btn sm ghost" data-act="quizimportopen">题库数据导入</button></div>
        <div class="branch-list">${subjects.map(s => `<div class="branch ${active === s.name ? 'on' : ''}"
            data-act="subjectpick" data-name="${esc(s.name)}">
          <span class="nm">${esc(s.name)}</span><span class="tag gray">${s.quiz_count}</span>
          <button class="btn xs warn" data-act="subjectdelask" data-name="${esc(s.name)}" data-cnt="${s.quiz_count}">删除</button>
        </div>`).join('') || '<div class="empty">还没有科目分支</div>'}</div>
      </div>
      <div class="branch-right">
        <div class="panel-head">
          <button class="btn sm" data-act="quizaddopen" ${active ? '' : 'disabled'}>＋ 新增题库</button>
          <span class="sub">${active ? `当前分支：<b>${esc(active)}</b> · ${rows.length} 道题` : '未选择分支，请在左侧点一个科目'}</span>
        </div>
        <div class="vlist quiz-list">${rows.length ? `<table><tr><th>关</th><th>科目</th><th>题目</th><th>答案</th><th>操作</th></tr>
          ${rows.map(q => `<tr><td>${q.stage_id || '公共'}</td><td>${esc(q.subject)}</td><td>${esc(q.question)}</td>
            <td>${'ABCD'[q.answer] || ''}</td><td><div class="row" style="gap:5px">
              <button class="btn xs ghost" data-act="quizeditopen" data-id="${q.id}">修改</button>
              <button class="btn xs warn" data-act="quizdelask" data-id="${q.id}">删除</button></div></td></tr>`).join('')}</table>`
          : '<div class="empty">这个条件下没有题目</div>'}</div>
      </div>
    </div>
  </div>`;
}
function quizForm(q) {
  const opts = q ? (() => { try { return JSON.parse(q.options_json || '[]'); } catch (e) { return []; } })() : [];
  const stages = cache.stages || [];
  const pre = q ? 'eq' : 'nq';
  return `<label class="f">题干</label><input class="f" id="${pre}Q" value="${esc(q ? q.question : '')}" placeholder="例如：7 × 6 = ?">
    <div class="grid g4" style="margin-top:8px">
      ${['A', 'B', 'C', 'D'].map((x, i) => `<div><label class="f">选项 ${x}</label><input class="f" id="${pre}O${i}" value="${esc(opts[i] || '')}"></div>`).join('')}
    </div>
    <div class="grid g2" style="margin-top:8px">
      <div><label class="f">正确答案</label><select class="f" id="${pre}A">${['A','B','C','D'].map((x,i) =>
        `<option value="${i}" ${q && q.answer === i ? 'selected' : ''}>${x}</option>`).join('')}</select></div>
      <div><label class="f">归属关卡</label><select class="f" id="${pre}Stage"><option value="0" ${q && q.stage_id === 0 ? 'selected' : ''}>公共题池</option>
        ${stages.map(s => `<option value="${s.id}" ${q && q.stage_id === s.id ? 'selected' : ''}>第 ${s.id} 关 ${esc(s.name)}</option>`).join('')}</select></div>
    </div>
    <label class="f">解析（可选）</label><input class="f" id="${pre}E" value="${esc(q ? (q.explain || '') : '')}" placeholder="一句话讲清为什么">`;
}
function modalQuizAdd() {
  if (!cache.activeSubject) return toast('请先在左侧选择一个科目分支');
  modal(head('新增题库') + `<p class="sub">科目固定为当前选择的分支，不可修改。</p>
    <label class="f">科目</label><div class="fixed-subject">${esc(cache.activeSubject)}</div>
    ` + quizForm(null) + foot('添加', 'quizadd'));
}
function modalQuizEdit(id) {
  const q = (cache.quizzes || []).find(x => x.id === id);
  if (!q) return toast('找不到这道题');
  modal(head('修改题目') + quizForm(q) + foot('保存修改', 'quizupdate', `data-id="${id}"`));
}
function modalQuizImport() {
  modal(head('题库数据导入') +
    `<div class="row"><a class="btn sm ghost" id="quizTplLink" href="${esc(quizTemplateUrl())}" download="quiz_template.xlsx">⬇ 下载 Excel 样例</a></div>
    <label class="f">选择填写好的表格</label><input class="f" type="file" id="qfFile" accept=".xlsx,.csv">
    <div class="import-box" id="qImportBox" hidden>
      <div class="progress import-progress"><i id="qImportBar" style="width:0%"></i></div>
      <div class="import-msg" id="qImportMsg" role="status" aria-live="polite">正在准备导入…</div>
    </div>
    <div class="creating" id="modalBusyTip" hidden></div>
    <div class="modal-foot"><button class="btn ghost" data-act="close">关闭</button>
      <button class="btn" id="qImportBtn" data-act="quizimportgo">开始导入</button></div>`);
}
/* v1.6 题库导入：XHR 上传进度 + 解析进度 + 结果页内提示 */
function importQuizXhr(file, onProgress) {
  return new Promise((resolve) => {
    const xhr = new XMLHttpRequest();
    xhr.open('POST', '/api/parent/quizzes/import');
    xhr.setRequestHeader('X-Token', TOKEN);
    xhr.timeout = 60000;
    xhr.upload.onprogress = (e) => {
      if (e.lengthComputable && e.total > 0) onProgress(Math.round(e.loaded / e.total * 70));
    };
    xhr.upload.onload = () => onProgress(80);
    xhr.onload = () => {
      if (xhr.status === 401) { showLogin('链接失效或还没登录'); resolve({ ok: false, msg: '需要登录' }); return; }
      try { resolve(JSON.parse(xhr.responseText)); }
      catch (err) { resolve({ ok: false, msg: '服务器返回异常，导入失败' }); }
    };
    xhr.onerror = () => resolve({ ok: false, msg: '网络异常，导入失败，请检查服务是否在运行' });
    xhr.ontimeout = () => resolve({ ok: false, msg: '导入超时，请稍后重试' });
    const fd = new FormData(); fd.append('file', file);
    xhr.send(fd);
  });
}
async function runQuizImport() {
  const file = $('#qfFile')?.files?.[0];
  if (!file) return toast('请先选择填写好的 Excel / CSV 文件');
  const lname = (file.name || '').toLowerCase();
  if (!lname.endsWith('.xlsx') && !lname.endsWith('.csv')) return toast('请选择 .xlsx 或 .csv 文件');
  if (file.size === 0) return toast('文件是空的，请先按样例填写');
  if (file.size > 5 * 1024 * 1024) return toast('文件不能超过 5MB');

  const box = $('#qImportBox'), bar = $('#qImportBar'), msgEl = $('#qImportMsg'), btn = $('#qImportBtn');
  box.hidden = false;
  bar.style.width = '2%';
  msgEl.className = 'import-msg';
  msgEl.textContent = '正在上传文件…';
  btn.textContent = '导入中…';
  lockModal('<span class="spinner"></span>正在导入题库，完成前请勿关闭或操作其他功能…');
  toast('正在导入，请稍候…');

  let pct = 2, creep = null;
  const paint = (p, text) => {
    pct = Math.max(pct, Math.min(100, p));
    bar.style.width = pct + '%';
    msgEl.textContent = text;
  };
  let r;
  try {
    r = await importQuizXhr(file, (p) => {
      if (p >= 80) {
        paint(pct < 80 ? 80 : pct, '上传完成，正在解析并写入题库…');
        if (!creep) creep = setInterval(() => {
          if (pct < 95) paint(pct + 1, '上传完成，正在解析并写入题库…');
        }, 180);
      } else {
        paint(Math.max(p, 2), `正在上传 ${Math.max(p, 2)}%…`);
      }
    });
  } catch (err) {
    console.error(err);
    r = { ok: false, msg: '导入失败，请稍后重试' };
  }
  clearInterval(creep);
  unlockModal();
  btn.textContent = '开始导入';
  paint(100, r && r.ok ? '导入完成' : '导入失败');

  if (r && r.ok) {
    const errs = r.errors || [];
    msgEl.className = 'import-msg ok';
    msgEl.innerHTML = `导入成功：新增 <b>${r.added || 0}</b> 题，跳过重复 <b>${r.skipped || 0}</b> 题` +
      (r.new_subjects && r.new_subjects.length ? `，新建科目分支「${r.new_subjects.map(esc).join('、')}」` : '') + '。' +
      (errs.length ? `<ul>${errs.map(x => `<li>${esc(x)}</li>`).join('')}</ul>` : '');
    const footEl = $('#modal .modal-foot');
    if (footEl) footEl.innerHTML = '<button class="btn" data-act="close">完成</button>';
    toast(r.msg || '导入成功');
    cache.quizInit = false; cache.activeSubject = '';
    cache.quizFilter = { kw: '', subject: '', stage_id: '' };
    await load('quizzes'); render();
  } else {
    msgEl.className = 'import-msg fail';
    msgEl.textContent = `导入失败：${(r && r.msg) || '未知错误，请稍后重试'}`;
    btn.textContent = '重新导入';
    toast((r && r.msg) || '导入失败，请稍后重试');
  }
}

/* ---------------------------------------------------- 设备链接（v1.1 纵向 + 固定链接保护） */
function viewTokens() {
  const rows = cache.tokens || [];
  const base = cache.base || location.origin;
  const fixed = rows.filter(t => t.is_fixed).length;
  return `<div class="card"><h2>设备链接 🔗</h2>
    <p class="sub">孩子端不用记账号密码：给学习平板签发「孩子设备」链接，平板打开就能用。<b>每生成一条孩子链接都会新建一份独立档案</b>，不同孩子的学能、花园、收集、闯关进度互不影响。建库时的 ${fixed} 条固定链接不能停用或删除；新生成的链接可以启用、停用、删除。</p>
    <div class="panel-head"><button class="btn sm" data-act="tokenaddopen">＋ 生成链接</button>
      <span class="sub">共 ${rows.length} 条（固定 ${fixed} 条）</span></div>
    <div class="vlist">${rows.map(t => {
      const url = `${base}${t.role === 'kid' ? '/?k=' : '/parent?k='}${encodeURIComponent(t.token)}`;
      return `<div class="vrow ${t.enabled ? '' : 'off'}">
        <div class="vinfo"><b>${esc(t.label)}</b>
          <div class="row" style="margin-top:4px;gap:5px">
            <span class="tag ${t.role === 'kid' ? 'green' : 'r2'}">${t.role === 'kid' ? '孩子设备' : '家长设备'}</span>
            ${t.student_name ? `<span class="tag r2">${esc(t.student_name)}</span>` : ''}
            ${t.is_fixed ? '<span class="tag gray">固定链接</span>' : ''}
            <span class="tag ${t.enabled ? 'green' : 'gray'}">${t.enabled ? '启用' : '已停用'}</span></div></div>
        <input class="f link-input" readonly value="${esc(url)}" onclick="this.select()">
        ${t.is_fixed ? '' : `<button class="btn sm ghost" data-act="tokentoggle" data-token="${esc(t.token)}">${t.enabled ? '停用' : '启用'}</button>
          <button class="btn sm warn" data-act="tokendelask" data-token="${esc(t.token)}" data-label="${esc(t.label)}">删除</button>`}
      </div>`;
    }).join('') || '<div class="empty">还没有链接</div>'}</div>
  </div>`;
}
function modalTokenAdd() {
  modal(head('生成链接') + `<p class="sub">生成「孩子设备」链接时，会为这个孩子创建<b>全新的独立档案</b>，数据不会和其他孩子混在一起。</p>
    <label class="f">设备名称</label><input class="f" id="ntLabel" placeholder="例如：客厅平板">
    <label class="f">给谁用</label><select class="f" id="ntRole"><option value="kid">孩子设备（独立档案）</option><option value="parent">家长设备</option></select>
    <div id="ntKidWrap"><label class="f">孩子姓名</label><input class="f" id="ntKid" placeholder="例如：哥哥 / 妹妹" maxlength="12"></div>
    <div class="creating" id="modalBusyTip" hidden></div>
    ` + foot('添加', 'tokenadd'));
}

/* ---------------------------------------------------- 规则设置 */
function viewConfig() {
  const rows = cache.config || [];
  return `<div class="card"><h2>规则设置 ⚙️</h2>
    <p class="sub">数值可以慢慢调。建议守住一条：<b>学能只来自审批通过的打卡</b>——口子一开，游戏立刻变成刷分器。改完立即生效，不用重启。</p>
    ${rows.map(c => `<div class="qbox"><div class="spread">
      <div style="flex:1;min-width:180px"><b>${esc(c.cfg_key)}</b><div class="sub" style="margin:2px 0 0">${esc(c.memo || '')}</div></div>
      <div class="row"><input class="f" style="width:130px" id="cfg_${esc(c.cfg_key)}" value="${esc(c.cfg_value)}">
        <button class="btn sm" data-act="cfgsave" data-key="${esc(c.cfg_key)}">保存</button></div></div></div>`).join('')}
  </div>
  <div class="card"><h3>修改家长密码</h3>
    <div class="grid g2"><div><label class="f">原密码</label><input class="f" id="pwOld" type="password"></div>
      <div><label class="f">新密码（至少 6 位）</label><input class="f" id="pwNew" type="password"></div></div>
    <div style="margin-top:14px"><button class="btn" data-act="pwchange">修改密码</button></div>
  </div>`;
}

/* ---------------------------------------------------- 数据查看（v1.7 仅保留各孩子情况） */
function viewReport() {
  const rp = cache.report;
  if (!rp) return '<div class="card"><div class="empty">正在读取数据……</div></div>';
  const stats = rp.child_stats || [];
  return `<div class="card"><h2>数据查看 📊 <span class="tag ${cache.sid ? 'green' : 'r2'}">${cache.sid ? esc((cache.students || []).find(k => k.id === cache.sid)?.name || '孩子') : '全部孩子（汇总）'}</span></h2>
    <p class="sub">点孩子卡片展开查看该孩子的「打卡记录 / 闯关记录」；数据查看为只读视图，不支持删除。</p>
    <h3>各孩子情况 <span class="sub">（点孩子卡片在当前页面查看打卡 / 闯关记录）</span></h3>
    ${stats.length ? `<div class="grid g3">${stats.map(c =>
      `<div class="mini clickable ${cache.childSel && cache.childSel.sid === c.id ? 'on' : ''}" data-act="childopen" data-sid="${c.id}"><div class="nm">${esc(c.name)}</div>
        <div class="ds">学能 ${c.star_energy} · 快乐值 ${c.stardust} · 连击 ${c.streak} 天<br>
        打卡通过 ${c.approved} 天（扣减 ${c.deducted}）· 驳回 ${c.rejected} 天<br>
        闯关 ${c.attempt_count} 次 · 收集伙伴 ${c.species_count} 只</div>
        <span class="tag r2" style="margin-top:8px">查看打卡 / 闯关记录 →</span></div>`).join('')}</div>`
      : '<div class="empty">还没有孩子档案</div>'}
    ${childPanelHTML()}
  </div>`;
}

function childPanelHTML() {
  const sel = cache.childSel, rec = cache.childRec;
  if (!sel || !rec) return '';
  const nm = (cache.students || G.students || []).find(k => k.id === sel.sid)?.name || '孩子';
  let body = '';
  if (rec.kind === 'attempts') {
    body = rec.rows.length
      ? `<div class="vlist"><table><tr><th>提交时间</th><th>关卡</th><th>得分</th><th>详情</th></tr>${rec.rows.map(a =>
          `<tr><td>${esc(a.create_time)}</td><td>第 ${a.stage_id} 关</td><td>${a.score}/${a.total}</td>
            <td>${a.score < a.total ? `<button class="btn xs ghost" data-act="wrongdetail" data-id="${a.id}">详情</button>` : ''}</td></tr>`).join('')}</table></div>`
      : '<div class="empty">这个孩子还没有闯关记录</div>';
  } else {
    body = rec.rows.length
      ? `<div class="vlist"><table><tr><th>日期</th><th>提交时间</th><th>审核时间</th><th>状态</th><th>学能</th><th>详情</th></tr>${rec.rows.map(x =>
          `<tr><td>${esc(x.task_date)}</td><td>${esc(x.submit_time || '')}</td><td>${esc(x.approve_time || '')}</td>
            <td>${STATUS_TAG[x.status] || ''}</td><td>+${x.star_final}</td>
            <td>${(x.status === 3 || x.status === 4) ? `<button class="btn xs ghost" data-act="ckdetail" data-id="${x.id}">查看详情</button>` : ''}</td></tr>`).join('')}</table></div>`
      : '<div class="empty">这个孩子还没有打卡记录</div>';
  }
  return `<div class="child-panel" id="childPanel">
    <div class="spread"><h3>${esc(nm)}的记录</h3>
      <button class="btn xs ghost" data-act="childclose">收起</button></div>
    <div class="row" style="margin:10px 0">
      <button class="btn sm ${rec.kind === 'checkins' ? '' : 'ghost'}" data-act="childkind" data-sid="${sel.sid}" data-kind="checkins">打卡记录</button>
      <button class="btn sm ${rec.kind === 'attempts' ? '' : 'ghost'}" data-act="childkind" data-sid="${sel.sid}" data-kind="attempts">闯关记录</button>
      <span class="sub">共 ${rec.total} 条</span>
    </div>
    ${body}
    ${pager(rec.page, rec.pages, rec.total, 'childpage', `data-sid="${sel.sid}" data-kind="${rec.kind}"`)}
  </div>`;
}
async function openChildPanel(sid, kind = 'checkins', page = 1) {
  const r = await api(`/api/parent/child-records?sid=${sid}&kind=${encodeURIComponent(kind || 'checkins')}&page=${page || 1}&size=10`);
  if (!r.ok) return toast(r.msg);
  const rec = r.records;
  cache.childRecords = rec.rows || [];
  cache.childSel = { sid, kind: rec.kind, page: rec.page };
  cache.childRec = rec;
  render();
  const el = document.getElementById('childPanel');
  if (el && el.scrollIntoView) el.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function modalCheckinDetail(rid) {
  const r = (cache.childRecords || []).find(x => x.id === rid)
    || (cache.report?.checkins || []).find(x => x.id === rid) || (cache.checkins || []).find(x => x.id === rid);
  if (!r) return toast('找不到这条打卡');
  const items = parseItems(r.item_json);
  const ded = r.deductions || [];
  let body = `<p class="sub">孩子：${esc(r.student_name || '')}　|　日期：${esc(r.task_date)}<br>
    提交：${esc(r.submit_time || '')}　|　审核：${esc(r.approve_time || '')}<br>
    勾选任务：${items.length ? items.map(x => esc(x.name)).join('、') : '（无）'}</p>`;
  if (r.status === 4) {
    body += `<div class="qbox"><b>驳回缘由</b><p class="sub" style="margin:8px 0 0">${esc(r.approver_note || '家长未填写备注')}</p></div>`;
  }
  if (r.status === 3) {
    body += `<div class="qbox"><b>扣减明细（共扣 ${ded.reduce((s, d) => s + (d.penalty || 0), 0)} 学能）</b>
      ${ded.length ? `<table style="margin-top:8px"><tr><th>任务</th><th>扣分</th><th>扣分事由</th></tr>${ded.map(d =>
        `<tr><td>${esc(d.task_name)}</td><td>-${d.penalty}</td><td>${esc(d.note || '（未填写）')}</td></tr>`).join('')}</table>`
        : `<p class="sub" style="margin:8px 0 0">${esc(r.approver_note || '无明细')}</p>`}</div>`;
  }
  modal(head('打卡详情') + body + `<div class="modal-foot"><button class="btn ghost" data-act="close">关闭</button></div>`);
}

function modalWrongDetail(aid) {
  const a = (cache.childRecords || []).find(x => x.id === aid) || (cache.report?.attempts || []).find(x => x.id === aid);
  if (!a) return toast('找不到这条闯关记录');
  let rows = [];
  try { rows = JSON.parse(a.detail_json || '[]'); } catch (e) { rows = []; }
  const wrong = rows.filter(d => !d.correct);
  const boxes = wrong.length ? wrong.map((d, i) => `<div class="qbox">
      <div class="qt">错题 ${i + 1}. ${esc(d.question)}</div>
      <div class="result-no">✗ 你的答案：${d.your == null || d.your === '' ? '未作答' : ('ABCD'[d.your] || '?') + ' · ' + esc((d.options || [])[d.your] || '')}</div>
      <div class="result-ok" style="margin-top:4px">✓ 正确答案：${'ABCD'[d.answer]} · ${esc((d.options || [])[d.answer] || '')}</div>
      ${d.explain ? `<p class="sub" style="margin:6px 0 0">${esc(d.explain)}</p>` : ''}
    </div>`).join('') : '<div class="empty">这次没有错题</div>';
  modal(head('通关错题') + `<p class="sub">${esc(a.student_name || '')} · 第 ${a.stage_id} 关 · ${esc(a.create_time)} · 得分 ${a.score}/${a.total}</p>` +
    boxes + `<div class="modal-foot"><button class="btn ghost" data-act="close">关闭</button></div>`);
}

/* ---------------------------------------------------- 加载各页数据 */
async function load(what, status) {
  if (what === 'checkins') {
    const r = await api(`/api/parent/checkins?status=${status || 0}&sid=${cache.sid || 0}&page=${cache.reviewPage || 1}&size=10`);
    cache.checkins = r.checkins || [];
    cache.reviewTotal = r.total || 0;
    cache.reviewPages = r.pages || 1;
    cache.reviewPage = r.page || 1;
    cache.pendingCount = r.pending_count || 0;
  }
  if (what === 'tasks') {
    const r = await api('/api/parent/tasks'); cache.tasks = r.tasks || [];
    cache.icons = (await api('/api/parent/icons')).icons || [];
  }
  if (what === 'quizzes') {
    const f = cache.quizFilter || {};
    const p = new URLSearchParams();
    if (f.subject) p.set('subject', f.subject);
    if (f.stage_id !== '' && f.stage_id != null) p.set('stage_id', f.stage_id);
    if (f.kw) p.set('kw', f.kw);
    const r = await api('/api/parent/quizzes?' + p.toString());
    cache.quizzes = r.quizzes || []; cache.stages = r.stages || [];
    cache.subjects = (await api('/api/parent/subjects')).subjects || [];
    if (!cache.quizInit) {
      cache.quizInit = true;
      const first = cache.subjects[0];
      if (first) {
        cache.activeSubject = first.name;
        cache.quizFilter = { ...f, subject: first.name };
        return load('quizzes');
      }
    }
  }
  if (what === 'tokens') { const r = await api('/api/parent/tokens'); cache.tokens = r.tokens || []; cache.base = r.base || location.origin; }
  if (what === 'config') cache.config = (await api('/api/parent/config')).config || [];
  if (what === 'report') cache.report = (await api('/api/parent/report?sid=' + (cache.sid || 0))).report;
}
const NEED = { review: 'checkins', tasks: 'tasks', quizzes: 'quizzes', tokens: 'tokens', config: 'config', report: 'report' };

/* ---------------------------------------------------- 事件 */
document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]'); if (!el) return;
  const a = el.dataset.act;
  if (BUSY) { toast('正在处理，请稍候…'); return; }
  try {
    if (a === 'login') {
      const r = await api('/api/login', { role: 'parent', phone: $('#lgPhone').value, password: $('#lgPwd').value });
      if (!r.ok) return toast(r.msg);
      TOKEN = r.token; localStorage.setItem('ss_parent_token', TOKEN); await boot(); return;
    }
    if (a === 'tab') { TAB = el.dataset.k; if (NEED[TAB]) await load(NEED[TAB]); render(); return; }
    if (a === 'close') { closeModal(); return; }
    if (a === 'load') {
      if (el.dataset.what === 'checkins') { cache.reviewStatus = +(el.dataset.status || 0); cache.reviewPage = 1; }
      await load(el.dataset.what, el.dataset.status); render(); return;
    }
    if (a === 'reviewpending') { cache.reviewStatus = 1; cache.reviewPage = 1; await load('checkins', 1); render(); return; }
    if (a === 'reviewpage') { cache.reviewPage = +el.dataset.p || 1; await load('checkins', cache.reviewStatus); render(); return; }
    if (a === 'childopen') { await openChildPanel(+el.dataset.sid, 'checkins', 1); return; }
    if (a === 'childkind') { await openChildPanel(+el.dataset.sid, el.dataset.kind, 1); return; }
    if (a === 'childpage') { await openChildPanel(+el.dataset.sid, el.dataset.kind, +el.dataset.p); return; }
    if (a === 'childclose') { cache.childSel = null; cache.childRec = null; cache.childRecords = null; render(); return; }
    if (a === 'approve') {
      const r = await api(`/api/parent/checkin/${el.dataset.id}/approve`, { mode: el.dataset.mode });
      toast(r.msg); if (r.ok) { await load('checkins', cache.reviewStatus); await boot(); render(); } return;
    }
    if (a === 'rejectopen') { modalReject(+el.dataset.id); return; }
    if (a === 'rejectdo') {
      const note = ($('#rjNote').value || '').trim();
      if (!note) return toast('请先填写驳回缘由');
      const r = await api(`/api/parent/checkin/${el.dataset.id}/approve`, { mode: 'reject', note });
      toast(r.msg); if (r.ok) { closeModal(); await load('checkins', cache.reviewStatus); await boot(); render(); } return;
    }
    if (a === 'deductopen') { openDeductModal(+el.dataset.id); return; }
    if (a === 'deductadd') {
      const d = cache.deduct; if (!d) return;
      const used = new Set(d.rows.map(r => +r.task_id));
      const next = d.items.find(it => !used.has(it.id));
      if (!next) return toast('所有已勾选任务都已加入，不能重复选择');
      d.rows.push({ task_id: next.id, penalty: d.opts[0] || 2, note: '' });
      drawDeductRows(); return;
    }
    if (a === 'deductdel') {
      const d = cache.deduct; if (!d || d.rows.length <= 1) return;
      d.rows.splice(+el.dataset.i, 1); drawDeductRows(); return;
    }
    if (a === 'deductdo') {
      const d = cache.deduct; if (!d) return;
      const total = updateDeductTotal();
      if (total >= d.cap) return toast(`扣分总和已达上限（${d.cap} 学能），请调低扣分后再提交`);
      const r = await api(`/api/parent/checkin/${d.id}/deduct`, { items: d.rows });
      toast(r.msg); if (r.ok) { closeModal(); cache.deduct = null; await load('checkins', cache.reviewStatus); await boot(); render(); } return;
    }
    if (a === 'ckdetail') { modalCheckinDetail(+el.dataset.id); return; }
    if (a === 'wrongdetail') { modalWrongDetail(+el.dataset.id); return; }

    /* 任务菜单 */
    if (a === 'taskaddopen') { modalTaskAdd(); return; }
    if (a === 'taskadd') {
      const r = await api('/api/parent/tasks', { task_name: $('#ntName').value, icon: $('#ntIcon').value || 'book-cover',
        category: $('#ntCat').value, weekend_only: $('#ntWeekend').value === '1' });
      toast(r.msg); if (r.ok) { closeModal(); await load('tasks'); render(); } return;
    }
    if (a === 'tasktoggle') {
      const r = await api(`/api/parent/tasks/${el.dataset.id}/toggle`, {}, 'POST');
      toast(r.msg); if (!r.ok) render(); await load('tasks'); render(); return;
    }
    if (a === 'taskdelask') {
      const t = (cache.tasks || []).find(x => x.id === +el.dataset.id);
      confirmModal('删除任务', `确定删除任务「${t ? t.task_name : ''}」吗？删除后孩子端将不再显示这项任务。`,
        'taskdel', `data-id="${el.dataset.id}"`); return;
    }
    if (a === 'taskdel') {
      const r = await api(`/api/parent/tasks/${el.dataset.id}`, undefined, 'DELETE');
      toast(r.msg); if (r.ok) { closeModal(); await load('tasks'); render(); } return;
    }

    /* 题库管理 */
    if (a === 'quizsearch') {
      cache.quizFilter = { kw: $('#qKw').value.trim(), subject: $('#qSubject').value, stage_id: $('#qStage').value };
      cache.activeSubject = cache.quizFilter.subject;
      await load('quizzes'); render(); return;
    }
    if (a === 'quizreset') {
      cache.quizFilter = { kw: '', subject: cache.activeSubject || '', stage_id: '' };
      await load('quizzes'); render(); return;
    }
    if (a === 'subjectpick') {
      cache.activeSubject = el.dataset.name;
      cache.quizFilter = { ...(cache.quizFilter || {}), subject: el.dataset.name };
      await load('quizzes'); render(); return;
    }
    if (a === 'subjectaddopen') {
      modal(head('添加科目分支') + `<p class="sub">添加后会出现在左侧类目里，可以在右侧为该分支新增题目。</p>
        <label class="f">分支名称</label><input class="f" id="nsName" placeholder="例如：科学">` + foot('添加', 'subjectadd'));
      return;
    }
    if (a === 'subjectadd') {
      const r = await api('/api/parent/subjects', { name: $('#nsName').value });
      toast(r.msg); if (r.ok) { closeModal(); await load('quizzes'); render(); } return;
    }
    if (a === 'subjectdelask') {
      confirmModal('删除科目分支',
        `删除「${el.dataset.name}」后，该分支下的 ${el.dataset.cnt} 道题库数据也将被一并删除，且不可恢复！`,
        'subjectdel', `data-name="${esc(el.dataset.name)}"`); return;
    }
    if (a === 'subjectdel') {
      const name = el.dataset.name;
      const r = await api('/api/parent/subjects/' + encodeURIComponent(name), undefined, 'DELETE');
      toast(r.msg);
      if (r.ok) { closeModal(); if (cache.activeSubject === name) { cache.activeSubject = ''; cache.quizInit = false; }
        cache.quizFilter = { ...(cache.quizFilter || {}), subject: '' }; await load('quizzes'); render(); } return;
    }
    if (a === 'quizimportopen') { modalQuizImport(); return; }
    if (a === 'quizimportgo') { await runQuizImport(); return; }
    if (a === 'quizaddopen') { modalQuizAdd(); return; }
    if (a === 'quizeditopen') { modalQuizEdit(+el.dataset.id); return; }
    const readQuiz = (pre) => {
      const opts = [0, 1, 2, 3].map(i => $(`#${pre}O${i}`).value.trim()).filter(Boolean);
      return { question: $(`#${pre}Q`).value, options: opts, answer: +$(`#${pre}A`).value,
        stage_id: +$(`#${pre}Stage`).value, explain: $(`#${pre}E`).value };
    };
    if (a === 'quizadd') {
      const r = await api('/api/parent/quizzes', { ...readQuiz('nq'), subject: cache.activeSubject });
      toast(r.msg); if (r.ok) { closeModal(); await load('quizzes'); render(); } return;
    }
    if (a === 'quizupdate') {
      const r = await api(`/api/parent/quizzes/${el.dataset.id}`, readQuiz('eq'), 'PUT');
      toast(r.msg); if (r.ok) { closeModal(); await load('quizzes'); render(); } return;
    }
    if (a === 'quizdelask') {
      confirmModal('删除题目', '确定删除这道题目吗？已有的答题记录不受影响。', 'quizdel',
        `data-id="${el.dataset.id}"`); return;
    }
    if (a === 'quizdel') {
      const r = await api(`/api/parent/quizzes/${el.dataset.id}`, undefined, 'DELETE');
      toast(r.msg); if (r.ok) { closeModal(); await load('quizzes'); render(); } return;
    }

    /* 设备链接 */
    if (a === 'tokenaddopen') { modalTokenAdd(); return; }
    if (a === 'tokenadd') {
      const role = $('#ntRole').value;
      const btn = el, oldText = btn.textContent;
      btn.textContent = '创建中…';
      lockModal('<span class="spinner"></span>正在创建孩子独立档案与专属链接，请稍候…');
      toast('正在创建链接，请稍候…');
      let r;
      try {
        r = await api('/api/parent/tokens', {
          label: $('#ntLabel').value || '新设备', role,
          student_name: role === 'kid' ? ($('#ntKid')?.value || '') : ''
        });
      } catch (err) {
        console.error(err);
        r = { ok: false, msg: '创建失败，请检查网络或服务是否在运行' };
      }
      unlockModal();
      if (!r || !r.ok) { btn.textContent = oldText; return toast((r && r.msg) || '创建失败，请稍后重试'); }
      btn.textContent = oldText;
      const url = location.origin + (role === 'kid' ? '/?k=' : '/parent?k=') + encodeURIComponent(r.token);
      modal(head('链接已生成') + `<p class="sub">${esc(r.msg)}</p>
        ${role === 'kid' ? `<p class="sub">孩子「${esc(r.student_name || '')}」的初始 PIN 是 <b>${esc(r.pin || '1234')}</b>，也可以只凭下面这条链接直接进入，不用记账号密码。</p>` : ''}
        <label class="f">${role === 'kid' ? '孩子端链接' : '家长端链接'}</label>
        <input class="f link-input" readonly value="${esc(url)}" onclick="this.select()">
        <div class="modal-foot"><button class="btn ghost" data-act="close">关闭</button></div>`);
      await load('tokens'); await boot(); render(); return;
    }
    if (a === 'tokentoggle') {
      const r = await api(`/api/parent/tokens/${encodeURIComponent(el.dataset.token)}/toggle`, {}, 'POST');
      toast(r.msg); if (r.ok) { await load('tokens'); render(); } return;
    }
    if (a === 'tokendelask') {
      confirmModal('删除链接', `确定删除「${el.dataset.label}」这条链接吗？删除后该设备将无法再用它访问。`,
        'tokendel', `data-token="${esc(el.dataset.token)}"`); return;
    }
    if (a === 'tokendel') {
      const r = await api(`/api/parent/tokens/${encodeURIComponent(el.dataset.token)}`, undefined, 'DELETE');
      toast(r.msg); if (r.ok) { closeModal(); await load('tokens'); render(); } return;
    }

    if (a === 'cfgsave') {
      const r = await api('/api/parent/config', { key: el.dataset.key, value: $(`#cfg_${el.dataset.key}`).value });
      toast(r.msg); if (r.ok) await boot(); return;
    }
    if (a === 'pwchange') {
      const r = await api('/api/parent/password', { old: $('#pwOld').value, new: $('#pwNew').value });
      toast(r.msg); return;
    }
  } catch (err) { unlockModal(); console.error(err); toast('出了点小问题，刷新再试'); }
});
document.addEventListener('change', async (e) => {
  if (BUSY) return;
  const drow = e.target.closest('#deductRows .deduct-row');
  if (drow && cache.deduct) {
    const d = cache.deduct, row = d.rows[+drow.dataset.i], f = e.target.dataset.f;
    if (f === 'task') row.task_id = +e.target.value;
    if (f === 'penalty') { row.penalty = +e.target.value; updateDeductTotal(); }
    if (f === 'note') row.note = e.target.value;
  }
  if (e.target.id === 'ntIcon') {
    const p = $('#iconPreview');
    if (p) p.innerHTML = ic(e.target.value) + `<span>${esc(e.target.value)}</span>`;
  }
  if (e.target.id === 'ntRole') {
    const w = $('#ntKidWrap');
    if (w) w.style.display = e.target.value === 'kid' ? '' : 'none';
  }
  if (e.target.id === 'kidSwitch') {
    cache.sid = +e.target.value || 0;
    cache.reviewPage = 1;
    cache.childSel = null; cache.childRec = null; cache.childRecords = null;
    await boot();
    if (NEED[TAB]) await load(NEED[TAB]);
    render();
  }
});
document.addEventListener('input', (e) => {
  if (BUSY) return;
  const drow = e.target.closest('#deductRows .deduct-row');
  if (drow && cache.deduct && e.target.dataset.f === 'note') {
    cache.deduct.rows[+drow.dataset.i].note = e.target.value;
  }
});
$('#mask').onclick = (e) => { if (e.target.id === 'mask' && !BUSY) closeModal(); };

(async () => {
  const r = await api('/api/bootstrap');
  if (!r.ok) { showLogin(); return; }
  G = r;
  if (r.students) cache.students = r.students;
  if (cache.sid == null) cache.sid = r.selected_sid || 0;
  await load(NEED.review); render();
})();
