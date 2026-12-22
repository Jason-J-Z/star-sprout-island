/* 快乐每一天 · 孩子端（原生 JS，零构建、零框架） */
'use strict';

const qs = new URLSearchParams(location.search);
const TOKEN = qs.get('k') || localStorage.getItem('ss_token') || '';
if (TOKEN) localStorage.setItem('ss_token', TOKEN);

let G = null, TAB = 'today', picked = new Set(), stageS = null, toastT = null, recentPage = 1;

const TABS = [
  { k: 'today', n: '今日任务', i: 'checklist' },
  { k: 'garden', n: '欢乐苗圃', i: 'seedling' },
  { k: 'gacha', n: '云朵扭蛋', i: 'star-swirl' },
  { k: 'sprouts', n: '我的伙伴', i: 'cat' },
  { k: 'build', n: '岛屿建造', i: 'block-house' },
  { k: 'stage', n: '云梯闯关', i: 'treasure-map' },
];

const $ = (s) => document.querySelector(s);
const esc = (s) => String(s == null ? '' : s).replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const ic = (n, cls = '') => `<img class="${cls}" src="/assets/icons/color/tint_${n}.svg" alt="">`;
const wic = (n, cls = '') => `<img class="${cls}" src="/assets/icons/color/white_${n}.svg" alt="">`;
const sp = (id) => (G.catalog.species.find(x => x.id === id) || {});
const bld = (id) => (G.catalog.buildings.find(x => x.id === id) || {});
const stg = (id) => (G.catalog.stages.find(x => x.id === id) || {});
const item = (k) => (G.catalog.items.find(x => x.item_key === k) || {});
const badge = (id) => (G.catalog.badges.find(x => x.id === id) || {});
const prog = (id) => (G.state.stages || []).find(x => x.stage_id === id) || {};
const plot = (n) => (G.state.garden || []).find(x => x.plot_no === n) || { plot_no: n, growth: 0 };
const owned = (id) => (G.state.collected || []).includes(id);

async function api(path, data) {
  const opt = { cache: 'no-store', headers: { 'X-Token': TOKEN, 'Content-Type': 'application/json' } };
  if (data !== undefined) { opt.method = 'POST'; opt.body = JSON.stringify(data); }
  const r = await fetch(path, opt);
  if (r.status === 401) { $('#view').innerHTML = `<div class="card"><h2>链接失效啦</h2><p class="sub">这个免登录链接无效或已被停用，请让家长在家长端「设备链接」里重新签发一条，再把新链接发给你。</p></div>`; throw new Error('401'); }
  return r.json();
}
function toast(msg) {
  const t = $('#toast'); t.textContent = msg; t.classList.add('show');
  clearTimeout(toastT); toastT = setTimeout(() => t.classList.remove('show'), 2600);
}
function pager(page, pages, total, act) {
  const p = Math.max(1, +page || 1), t = Math.max(1, +pages || 1);
  const nums = [];
  for (let n = 1; n <= t; n++) {
    if (n === 1 || n === t || Math.abs(n - p) <= 1) nums.push(n);
    else if (nums[nums.length - 1] !== '…') nums.push('…');
  }
  return `<div class="pager"><span class="sub">共 ${total} 条 · 第 ${p}/${t} 页</span>
    <div class="row" style="gap:5px">
      <button class="btn xs ghost" data-act="${act}" data-p="${Math.max(1, p - 1)}" ${p <= 1 ? 'disabled' : ''}>上一页</button>
      ${nums.map(n => n === '…' ? '<span class="sub">…</span>' :
        `<button class="btn xs ${n === p ? '' : 'ghost'}" data-act="${act}" data-p="${n}">${n}</button>`).join('')}
      <button class="btn xs ghost" data-act="${act}" data-p="${Math.min(t, p + 1)}" ${p >= t ? 'disabled' : ''}>下一页</button>
    </div></div>`;
}
function sound(n) {
  try { const a = new Audio(`/assets/audio/${n}.wav`); a.volume = .5; a.play().catch(() => {}); } catch (e) {}
}
function modal(html) { $('#modal').innerHTML = html; $('#mask').classList.add('show'); }
function closeModal() { $('#mask').classList.remove('show'); }
function head(t) { return `<button class="close" data-act="close">×</button><h2>${esc(t)}</h2>`; }

async function refresh() {
  const r = await api('/api/bootstrap');
  if (!r.ok) return;
  G = r; render();
}
function render() {
  if (!G) return;
  const s = G.state.student || {};
  $('#rEnergy').textContent = s.star_energy ?? 0;
  $('#rDust').textContent = s.stardust ?? 0;
  $('#rStreak').textContent = (G.state.streak || {}).current_days ?? 0;
  $('#tabs').innerHTML = TABS.map(t =>
    `<button class="tab ${TAB === t.k ? 'on' : ''}" data-act="tab" data-k="${t.k}">${ic(t.i)}${t.n}</button>`).join('');
  const fn = { today: viewToday, garden: viewGarden, gacha: viewGacha, sprouts: viewSprouts,
               build: viewBuild, stage: viewStage }[TAB];
  $('#view').innerHTML = fn ? fn() : '';
}

/* ------------------------------------------------ 今日任务 */
function viewToday() {
  const st = G.state.streak || {}, cfg = G.catalog.config;
  const today = G.state.today_checkin;
  const statusTxt = { 1: '已提交，等家长审核', 2: '已通过 ✓', 3: '已通过（有扣减）', 4: '被驳回，明天再来' };
  const done = today && today.status !== 1;
  const checked = today ? new Set((JSON.parse(today.item_json || '[]')).map(x => x.id)) : new Set();
  if (!today) picked = picked || new Set();
  const list = G.tasks.length ? G.tasks.map(t => {
    const on = today ? checked.has(t.id) : picked.has(t.id);
    return `<div class="task ${on ? 'done' : ''}" data-act="task" data-id="${t.id}">
      ${ic(t.icon, 'ic')}<div class="nm">${esc(t.task_name)}</div>
      <span class="tag ${t.category === 'life' ? 'r2' : ''}">${t.category === 'life' ? '生活' : '学习'}</span>
      ${t.weekend_only ? '<span class="tag gray">仅周末</span>' : ''}<div class="box"></div></div>`;
  }).join('') : '<div class="empty">家长还没有添加任务哦</div>';

  const streakNeed = +(cfg.streak_days || 7);
  const pct = Math.min(100, Math.round((st.current_days || 0) % streakNeed / streakNeed * 100));
  return `
  <div class="card">
    <h2>今天要做的事 🌱</h2>
    <p class="sub">勾好今天完成的事，交给家长审核。学能只看「今天有没有认真做」，勾得多不会多发，所以不用乱勾。${cfg.fast_deadline ? `学习日 ${esc(cfg.fast_deadline)} 前交还有快手加成。` : ''}</p>
    <div class="grid g2">${list}</div>
    <div class="row" style="margin-top:16px">
      <button class="btn" data-act="checkin" ${done ? 'disabled' : ''}>${done ? statusTxt[today.status] : '交给家长审核 →'}</button>
      ${today && today.status === 1 ? '<span class="tag">等待审核中，可以再改勾选</span>' : ''}
    </div>
  </div>
  <div class="card">
    <div class="spread"><h3 style="margin:0">连续打卡 ${st.current_days || 0} 天</h3><span class="tag sun">满 ${streakNeed} 天有连击大奖</span></div>
    <div class="progress"><i style="width:${pct}%"></i></div>
    <p class="sub" style="margin:10px 0 0">最好成绩 ${st.best_days || 0} 天${st.pending_star ? `；有 ${st.pending_star} 学能超过每日上限，会顺延到下次审核一起发。` : ''}</p>
  </div>
  <div class="card">
    <h3>最近几天</h3>
    ${(G.state.recent_checkins || []).length ? (() => {
      const rec = G.state.recent_checkins, pages = Math.max(1, Math.ceil(rec.length / 10));
      const p = Math.min(Math.max(1, recentPage), pages); recentPage = p;
      return `<div class="vlist"><table><tr><th>日期</th><th>状态</th><th>学能</th><th>快乐值</th></tr>${rec.slice((p - 1) * 10, p * 10).map(r =>
        `<tr><td>${esc(r.task_date)}</td><td>${['', '待审', '通过', '扣减通过', '驳回'][r.status]}</td><td>+${r.star_final}</td><td>+${r.dust_final}</td></tr>`).join('')}</table></div>
        ${pager(p, pages, rec.length, 'recentpage')}`;
    })() : '<div class="empty">还没有记录，今天开始吧</div>'}
  </div>`;
}

/* ------------------------------------------------ 欢乐苗圃 */
function viewGarden() {
  const cfg = G.catalog.config;
  const need = +(cfg.garden_harvest_exp || 100);
  const maxPlots = G.catalog.species.length;   // 花盆总量 = 云朵扭蛋图鉴进度总数
  const unlocked = Math.min(maxPlots, G.state.garden_unlocked || 1);
  const seeds = (G.state.collected || []).length;
  const cells = [];
  const stages = ['种子', '嫩芽', '小叶', '花苞', '星果'];
  for (let n = 1; n <= maxPlots; n++) {
    const isOpen = n <= unlocked;
    const p = plot(n), s = sp(p.species_id);
    const exp = Math.min(need, +(p.exp || 0));
    const watered = p.water_date === G.state.date;
    const stage = stages[Math.min(4, Math.floor(exp / (need / 4)))];
    cells.push(`<div class="mini ${isOpen ? '' : 'locked'}">
      ${!isOpen ? `<div class="icon-box">${ic('padlock')}</div>`
        : p.species_id ? `<img class="art" src="${s.icon}" alt="${esc(s.name)}">`
        : `<div class="icon-box">${ic('seedling')}</div>`}
      <div class="nm">第 ${n} 格${isOpen ? '' : ' · 未解锁'}</div>
      <div class="ds">${!isOpen ? '推进云朵扭蛋图鉴进度解锁'
        : p.species_id ? `${esc(s.name)} · ${stage}<br>经验 ${exp}/${need}`
        : '还没有种下欢乐苗种子'}</div>
      ${isOpen ? `<div class="progress"><i style="width:${exp / need * 100}%"></i></div>` : ''}
      <div class="acts garden-acts">
        ${!isOpen ? '' : !p.species_id ? `<button class="btn sm ghost" data-act="plantpick" data-plot="${n}">种植</button>` : ''}
        ${p.species_id && exp < need ? `<button class="btn sm" data-act="garden" data-plot="${n}" data-do="water" ${watered ? 'disabled' : ''}>${watered ? '今日已浇' : '浇水'}</button>
          <button class="btn sm ghost" data-act="garden" data-plot="${n}" data-do="fertilizer">施肥</button>
          <button class="btn sm ghost" data-act="reseedpick" data-plot="${n}">更换种子</button>` : ''}
        ${p.species_id && exp >= need ? `<button class="btn sm sun" data-act="garden" data-plot="${n}" data-do="harvest">收获</button>
          <button class="btn sm ghost" data-act="reseedpick" data-plot="${n}">更换种子</button>` : ''}
      </div></div>`);
  }
  return `<div class="card"><h2>欢乐苗圃 🪴</h2>
    <p class="sub">花盆总数与云朵扭蛋的图鉴进度总数一致（共 <b>${maxPlots}</b> 块），图鉴已收集 <b>${seeds}</b> 种欢乐苗，当前已解锁 <b>${unlocked}/${maxPlots}</b> 块花盆。种子种下时经验为 <b>0</b>，浇水、施肥能让它慢慢长大，经验满 ${need} 即可收获星果换快乐值。更换种子会清空经验。</p>
    <div class="grid g3">${cells.join('')}</div>
    <div class="row" style="margin-top:14px"><span class="tag">露水壶 ×${G.state.inventory.water || 0}</span><span class="tag r3">营养肥料 ×${G.state.inventory.fertilizer || 0}</span><button class="btn sm ghost" data-act="shop">去快乐商店换道具</button></div>
  </div>`;
}

/* ------------------------------------------------ 云朵扭蛋 */
function viewGacha() {
  const cost = +(G.catalog.config.gacha_cost || 80);
  return `<div class="card" style="text-align:center">
    <h2>云朵扭蛋 ☁️</h2>
    <p class="sub">花 ${cost} 学能摇一次云朵，认识一位新的欢乐苗伙伴。学能只能靠认真完成作业获得，所以每一只都来之不易。</p>
    <div class="egg" id="egg">${wic('star-swirl')}</div>
    <div class="row" style="justify-content:center">
      <button class="btn sun" data-act="gacha">摇一次（${cost} 学能）</button>
      <button class="btn ghost" data-act="gacha" data-ticket="1">用云朵券（${G.state.inventory.gacha_ticket || 0}）</button>
    </div>
    <p class="sub" style="margin-top:14px">图鉴进度 ${G.state.collected.length} / ${G.catalog.species.length}　·　重复抽到的伙伴会化成 60 点经验</p>
    <div class="progress"><i style="width:${G.state.collected.length / G.catalog.species.length * 100}%"></i></div>
  </div>
  <div class="card"><h3>最近摇到的</h3>
    ${(G.state.gacha_recent || []).length ? `<div class="grid g4">${G.state.gacha_recent.map(r => {
      const s = sp(r.species_id);
      return `<div class="mini"><img class="art" src="${s.icon}" alt=""><div class="nm">${esc(s.name)}</div><span class="tag ${r.is_new ? 'green' : 'gray'}">${r.is_new ? '新朋友' : '重复'}</span></div>`;
    }).join('')}</div>` : '<div class="empty">还没有摇过，试试看吧</div>'}
  </div>`;
}

/* ------------------------------------------------ 我的伙伴 */
function viewSprouts() {
  const rows = (G.state.sprouts || []).map(r => {
    const s = sp(r.species_id);
    return `<div class="mini">
      <span class="corner tag r${s.rarity}">${'★'.repeat(s.rarity)}</span>
      <img class="art" src="${s.icon}" alt="">
      <div class="nm">${esc(r.nickname || s.name)}</div>
      <div class="ds">Lv.${r.level} · ${s.element}系<br>${esc(s.theme)}</div>
      <div class="progress"><i style="width:${r.total_exp % 100}%"></i></div>
      <div class="acts">
        <button class="btn sm" data-act="feed" data-id="${r.id}">投喂 ${s.feed_cost}</button>
        <button class="btn sm ghost" data-act="rename" data-id="${r.id}">改名</button>
      </div></div>`;
  }).join('');
  return `<div class="card"><h2>我的伙伴 🐣</h2>
    <p class="sub">投喂学能让伙伴升级（每 100 经验升 1 级）。给伙伴起名字需要「改名卡」，改名后会在页面内统一提示。</p>
    <div class="grid g3">${rows || '<div class="empty">还没有伙伴，去云朵扭蛋看看</div>'}</div>
  </div>`;
}

/* ------------------------------------------------ 岛屿建造 */
function viewBuild() {
  const cards = G.catalog.buildings.map(b => {
    const has = G.state.buildings.includes(b.id);
    const can = (G.state.student.star_energy || 0) >= b.cost;
    return `<div class="mini ${has ? '' : (can ? '' : 'locked')}">
      <span class="corner tag ${has ? 'green' : ''}">${has ? '已建成' : b.cost + ' 学能'}</span>
      <img class="art" src="${b.icon}" alt="">
      <div class="nm">${esc(b.name)}</div><div class="ds">${esc(b.intro)}</div>
      ${b.need_stage ? `<span class="tag r2">需通关第 ${b.need_stage} 关</span>` : ''}
      <div class="acts">${has ? '' : `<button class="btn sm" data-act="build" data-id="${b.id}">建造</button>`}</div>
    </div>`;
  }).join('');
  return `<div class="card"><h2>岛屿建造 🏡</h2>
    <p class="sub">用攒下来的学能一点点把小岛盖起来。越往后的建筑越贵，也越亮。</p>
    <div class="grid g3">${cards}</div></div>`;
}

/* ------------------------------------------------ 云梯闯关 */
function viewStage() {
  if (stageS) return viewQuiz();
  const cfg = G.catalog.config;
  const lo = +(cfg.stage_min_questions || 5), hi = +(cfg.stage_max_questions || 20);
  const cards = G.catalog.stages.map(s => {
    const p = prog(s.id), stars = p.stars || 0;
    return `<div class="mini">
      <span class="corner tag ${p.cleared ? 'green' : ''}">${p.cleared ? '已通关' : '未通关'}</span>
      <div class="icon-box">${ic(s.icon.replace('/assets/icons/', '').replace('.svg', ''))}</div>
      <div class="nm">第 ${s.id} 关 · ${esc(s.name)}</div>
      <div class="ds">${esc(s.theme)} · 随机 ${lo}~${hi} 题<br>按当次题数折算及格线</div>
      <div style="color:var(--sun);font-weight:800">${'★'.repeat(stars)}${'☆'.repeat(3 - stars)}</div>
      <div class="acts"><button class="btn sm" data-act="stage" data-id="${s.id}">${p.cleared ? '再挑战' : '开始'}</button></div>
    </div>`;
  }).join('');
  return `<div class="card"><h2>云梯闯关 🪜</h2>
    <p class="sub">每一关都是一段小小的学科挑战，题目原创、每次进入随机抽题：以本关题库为主，另外混入约 10% 的公共题库数据（公共题池为空时全部用本关题库）。通关给快乐值和星星。</p>
    <div class="grid g3">${cards}</div></div>`;
}

function viewQuiz() {
  const s = stageS.stage;
  return `<div class="card">
    <div class="spread"><h2>第 ${s.id} 关 · ${esc(s.name)}</h2><button class="btn sm ghost" data-act="stagequit">退出</button></div>
    <p class="sub">${esc(s.intro)}　本次 ${stageS.questions.length} 题，答对 ${s.pass_score} 题即可通关${stageS.mix ? `（本关题 ${stageS.mix.stage} 道 + 公共题 ${stageS.mix.public} 道）` : ''}。</p>
    ${stageS.questions.map((q, idx) => `<div class="qbox" data-qbox="${q.id}">
      <div class="qt">${idx + 1}. ${esc(q.question)} <span class="tag gray">${esc(q.subject)}</span>${q.source === 'public' ? '<span class="tag r3">公共题</span>' : ''}</div>
      ${q.options.map((o, i) => `<div class="opt ${stageS.answers[q.id] == i ? 'sel' : ''} ${(stageS.removed[q.id] || []).includes(i) ? 'gone' : ''}"
          data-act="opt" data-q="${q.id}" data-i="${i}"><span class="k">${'ABCD'[i]}</span>${esc(o)}</div>`).join('')}
      <button class="btn sm ghost" data-act="hint" data-q="${q.id}" ${(stageS.removed[q.id] || []).length ? 'disabled' : ''}>${(stageS.removed[q.id] || []).length ? '已使用提示卡' : '用提示卡去掉一个错误项'}（${G.state.inventory.hint || 0}）</button>
    </div>`).join('')}
    <button class="btn wide" data-act="stagesubmit">交卷 →</button>
  </div>`;
}

/* ------------------------------------------------ 弹层：图鉴 / 徽章 / 快乐商店 */
function modalDex() {
  const cards = G.catalog.species.map(s => {
    const has = owned(s.id);
    return `<div class="mini ${has ? '' : 'locked'}">
      <span class="corner tag r${s.rarity}">${'★'.repeat(s.rarity)}</span>
      <img class="art" src="${s.icon}" alt="">
      <div class="nm">${has ? esc(s.name) : '？？？'}</div>
      <div class="ds">${has ? esc(s.intro) : '还没有遇见'}</div>
      ${has ? `<span class="tag r2">${esc(s.element)}系</span>` : ''}
    </div>`;
  }).join('');
  modal(head(`欢乐苗图鉴（${G.state.collected.length}/${G.catalog.species.length}）`) +
    `<p class="sub">每一位的形象、名字和介绍都由本项目原创绘制与撰写。</p><div class="grid g4">${cards}</div>`);
}
function modalBadge() {
  const cards = G.catalog.badges.map(b => {
    const has = G.state.badges.includes(b.id);
    return `<div class="mini ${has ? '' : 'locked'}"><div class="icon-box">${ic(b.icon.replace('/assets/icons/', '').replace('.svg', ''))}</div>
      <div class="nm">${esc(b.name)}</div><div class="ds">${esc(b.intro)}</div>
      <span class="tag ${has ? 'green' : 'gray'}">${has ? '已获得' : '未获得'}</span></div>`;
  }).join('');
  modal(head('我的徽章') + `<div class="grid g3">${cards}</div>`);
}
function modalShop() {
  const rows = G.catalog.items.map(i => `<div class="mini">
    <div class="icon-box">${ic(i.icon.replace('/assets/icons/', '').replace('.svg', ''))}</div>
    <div class="nm">${esc(i.name)}</div><div class="ds">${esc(i.intro)}</div>
    <span class="tag sun">${i.price} 快乐值</span> <span class="tag gray">持有 ${G.state.inventory[i.item_key] || 0}</span>
    <div class="acts"><button class="btn sm" data-act="buy" data-key="${i.item_key}">换 1 个</button></div></div>`).join('');
  modal(head('快乐商店') + `<p class="sub">快乐值来自云梯闯关和苗圃收获，这里集中了所有能用的小道具。当前快乐值：<b>${G.state.student.stardust}</b></p><div class="grid g3">${rows}</div>`);
}
function modalPlant(plotNo) {
  const list = (G.state.collected || []).map(id => sp(id)).map(s =>
    `<div class="mini" data-act="plantpickgo" data-plot="${plotNo}" data-sid="${s.id}" style="cursor:pointer">
      <img class="art" src="${s.icon}" alt=""><div class="nm">${esc(s.name)}</div></div>`).join('');
  modal(head('选一颗欢乐苗种子种下') + `<p class="sub">种下后经验从 0 开始，浇水施肥才会长大。</p>` +
    (list ? `<div class="grid g4">${list}</div>` : '<div class="empty">还没有收集到欢乐苗种子，先去云朵扭蛋吧</div>'));
}
function modalRename(sproutId) {
  const r = (G.state.sprouts || []).find(x => x.id === sproutId);
  if (!r) return toast('找不到这只伙伴');
  const s = sp(r.species_id);
  modal(head('给伙伴改名') + `<p class="sub">当前名字「${esc(r.nickname || s.name)}」，改名需要 1 张「改名卡」（持有 ${G.state.inventory.name_card || 0} 张）。</p>
    <label class="f">新昵称（最多 8 个字）</label><input class="f" id="rnName" maxlength="8" placeholder="例如：小芽">
    <div class="modal-foot"><button class="btn ghost" data-act="close">取消</button>
      <button class="btn" data-act="renamedo" data-id="${sproutId}">确认改名</button></div>`);
}
/* 更换种子：先选新伙伴，再弹窗提醒成长值清空 */
function modalReseed(plotNo) {
  const p = plot(plotNo), cur = sp(p.species_id);
  const list = (G.state.collected || []).filter(id => id !== p.species_id).map(id => sp(id)).map(s =>
    `<div class="mini" data-act="reseedchoose" data-plot="${plotNo}" data-sid="${s.id}" style="cursor:pointer">
      <img class="art" src="${s.icon}" alt=""><div class="nm">${esc(s.name)}</div></div>`).join('');
  modal(head('更换种子') +
    `<p class="sub">第 ${plotNo} 格现在种的是「${esc(cur.name || '')}」，经验 ${p.exp || 0}。⚠️ 更换后经验会清空为 0，要重新从种子开始长。先选一颗新种子：</p>` +
    (list ? `<div class="grid g4">${list}</div>` : '<div class="empty">还没有别的欢乐苗种子可换，先去云朵扭蛋认识新朋友</div>') +
    `<div class="modal-foot"><button class="btn ghost" data-act="close">取消</button></div>`);
}
function modalReseedConfirm(plotNo, sid) {
  const p = plot(plotNo), cur = sp(p.species_id), next = sp(sid);
  modal(head('确认更换种子') +
    `<p class="sub">要把第 ${plotNo} 格的「${esc(cur.name || '')}」换成「${esc(next.name || '')}」吗？<br>
     <b>当前经验 ${p.exp || 0} 将被清空为 0</b>，浇水进度重新开始，此操作不可撤销。</p>` +
    `<div class="modal-foot"><button class="btn ghost" data-act="close">取消</button>
      <button class="btn sun" data-act="reseedgo" data-plot="${plotNo}" data-sid="${sid}">确认更换</button></div>`);
}

/* ------------------------------------------------ 事件 */
document.addEventListener('click', async (e) => {
  const el = e.target.closest('[data-act]');
  if (!el) return;
  const a = el.dataset.act;
  try {
    if (a === 'tab') { TAB = el.dataset.k; stageS = null; render(); return; }
    if (a === 'close') { closeModal(); return; }
    if (a === 'dex') { modalDex(); return; }
    if (a === 'badge') { modalBadge(); return; }
    if (a === 'shop') { modalShop(); return; }
    if (a === 'task') {
      const id = +el.dataset.id;
      if (G.state.today_checkin && G.state.today_checkin.status !== 1) return toast('今天的打卡已审核，明天再来吧');
      picked.has(id) ? picked.delete(id) : picked.add(id); render(); sound('click'); return;
    }
    if (a === 'checkin') {
      const r = await api('/api/checkin', { items: [...picked] });
      toast(r.msg); if (r.ok) { sound('checkin'); await refresh(); } return;
    }
    if (a === 'recentpage') { recentPage = +el.dataset.p || 1; render(); return; }
    if (a === 'gacha') {
      if (el.dataset.ticket && !(G.state.inventory.gacha_ticket || 0)) {
        return toast('没有云朵券啦，需要去快乐商店兑换');
      }
      const egg = $('#egg'); if (egg) egg.classList.add('shake');
      const r = await api('/api/gacha', { use_ticket: !!el.dataset.ticket });
      if (egg) egg.classList.remove('shake');
      if (!r.ok) return toast(r.msg);
      sound('gacha');
      const s = r.species;
      modal(head('云朵打开啦！') + `<div style="text-align:center" class="reveal">
        <img src="${s.icon}" style="width:150px;height:150px;margin:0 auto" alt="">
        <h3 style="font-size:22px;margin:6px 0">${esc(s.name)} <span class="tag r${s.rarity}">${'★'.repeat(s.rarity)}</span></h3>
        <p class="sub">${esc(s.intro)}</p><p class="sub">${esc(r.msg)}${(r.new_badges || []).length ? `　获得徽章：${r.new_badges.map(b => b.name).join('、')}` : ''}</p>
        <button class="btn" data-act="close">收下</button></div>`);
      await refresh(); return;
    }
    if (a === 'plantpick') { modalPlant(+el.dataset.plot); return; }
    if (a === 'reseedpick') { modalReseed(+el.dataset.plot); return; }
    if (a === 'reseedchoose') { modalReseedConfirm(+el.dataset.plot, +el.dataset.sid); return; }
    if (a === 'reseedgo') {
      const r = await api('/api/garden', { plot_no: +el.dataset.plot, action: 'reseed', species_id: +el.dataset.sid });
      toast(r.msg); if (r.ok) { closeModal(); sound('click'); await refresh(); } return;
    }
    if (a === 'plantpickgo' || a === 'garden') {
      const d = a === 'plantpickgo'
        ? { plot_no: +el.dataset.plot, action: 'plant', species_id: +el.dataset.sid }
        : { plot_no: +el.dataset.plot, action: el.dataset.do };
      const r = await api('/api/garden', d);
      toast(r.msg); if (r.ok) { sound(a === 'plantpickgo' ? 'checkin' : 'click'); closeModal(); await refresh(); } return;
    }
    if (a === 'build') {
      const r = await api('/api/building/unlock', { id: +el.dataset.id });
      toast(r.msg); if (r.ok) { sound('levelup'); await refresh(); } return;
    }
    if (a === 'feed') {
      const r = await api('/api/sprout/feed', { id: +el.dataset.id });
      toast(r.msg); if (r.ok) { sound('levelup'); await refresh(); } return;
    }
    if (a === 'rename') { modalRename(+el.dataset.id); return; }
    if (a === 'renamedo') {
      const name = ($('#rnName').value || '').trim();
      if (!name) return toast('新昵称不能为空');
      const r = await api('/api/sprout/rename', { id: +el.dataset.id, nickname: name });
      toast(r.msg); if (r.ok) { closeModal(); await refresh(); } return;
    }
    if (a === 'buy') {
      const r = await api('/api/shop/buy', { key: el.dataset.key, qty: 1 });
      toast(r.msg); if (r.ok) { sound('click'); await refresh(); modalShop(); } return;
    }
    if (a === 'stage') {
      // v1.7：带时间戳并禁用缓存，确保每次进入关卡都拿到题库最新题目
      const r = await api(`/api/stage/${el.dataset.id}/questions?t=${Date.now()}`);
      if (!r.ok) return toast(r.msg);
      stageS = { stage: r.stage, questions: r.questions, mix: r.mix, answers: {}, removed: {} };
      render(); window.scrollTo(0, 0); return;
    }
    if (a === 'stagequit') { stageS = null; render(); return; }
    if (a === 'opt') {
      const q = +el.dataset.q; stageS.answers[q] = +el.dataset.i; render(); return;
    }
    if (a === 'hint') {
      const qid = +el.dataset.q;
      if ((stageS.removed[qid] || []).length) return toast('这道题已经用过提示卡啦');
      const r = await api('/api/stage/hint', { qid });
      // v1.8：无论成功失败都以服务端返回的剩余数量为准，修复用掉提示卡后数量不减少的问题
      if (typeof r.hint_left === 'number') G.state.inventory.hint = r.hint_left;
      if (!r.ok) { if (!r.hint_left) G.state.inventory.hint = 0; render(); return toast(r.msg); }
      G.state.inventory.hint = typeof r.hint_left === 'number'
        ? r.hint_left : Math.max(0, (G.state.inventory.hint || 0) - 1);
      stageS.removed[qid] = [...(stageS.removed[qid] || []), r.remove];
      toast(r.msg || '去掉一个错误选项');
      render(); return;
    }
    if (a === 'stagesubmit') {
      const r = await api(`/api/stage/${stageS.stage.id}/submit`, { answers: stageS.answers });
      if (!r.ok) return toast(r.msg);
      sound(r.cleared ? 'stagewin' : 'oops');
      const wrong = (r.detail || []).filter(d => !d.correct);
      const detail = wrong.length ? wrong.map((d, i) => `<div class="qbox"><div class="qt">错题 ${i + 1}. ${esc(d.question)}</div>
        <div class="result-no">✗ 你的答案：${d.your == null ? '未作答' : ('ABCD'[d.your] || '?') + ' · ' + esc((d.options || [])[d.your] || '')}</div>
        <div class="result-ok" style="margin-top:4px">✓ 正确答案：${'ABCD'[d.answer]} · ${esc((d.options || [])[d.answer] || '')}</div>
        <p class="sub" style="margin:6px 0 0">${esc(d.explain || '')}</p></div>`).join('')
        : '<div class="empty">全部答对，太棒啦！</div>';
      modal(head(`答对 ${r.score} / ${r.total} 题`) +
        `<p class="sub">${esc(r.msg)}${(r.new_badges || []).length ? `　新徽章：${r.new_badges.map(b => b.name).join('、')}` : ''}${wrong.length ? `　以下只显示 ${wrong.length} 道错题：` : ''}</p>
         ${detail}<button class="btn wide" data-act="close">知道啦</button>`);
      stageS = null; await refresh(); return;
    }
  } catch (err) { console.error(err); if (err.message !== '401') toast('出了点小问题，刷新页面再试试'); }
});

$('#btnDex').onclick = modalDex;
$('#btnBadge').onclick = modalBadge;
$('#btnShop').onclick = modalShop;
$('#mask').onclick = (e) => { if (e.target.id === 'mask') closeModal(); };

if (!TOKEN) {
  $('#view').innerHTML = `<div class="card"><h2>需要家长的专属链接 🔑</h2>
    <p class="sub">为了不让孩子自己注册账号，本应用使用「免登录链接」。请让家长在家长端「设备链接」里签发一条「孩子设备」链接，用那个链接打开本页面即可。</p>
    <p class="sub">如果家长还没部署好，请先看项目里的《小白部署教程》。</p></div>`;
} else {
  refresh().catch(() => {});
}
