/* =====================================================================
   學生群組（例如「中文健身房」）：群組清單與功能開關
   純計算，不碰網頁和 Firebase；tests/run.js 會單獨測。學生頁和學生日誌管理後台都會載入。

   資料（都在 portal/{老師uid}/ 底下）：
   - config/groups   { list: { 群組代號: { name, on: { 功能: true/false }, createdAt } } }
   - students/{grp_…}  群組成員那一份：{ group: 群組代號, name, … }。由後台建立，日誌不會寫、也不能清掉。
   - roster/{grp_…}    跟一般學生一樣（電子郵件對照表）

   沒有群組的學生（日誌來的一對一學生）每個功能都是開的。
   一對一學生也訂閱群組：不另外建成員，只在他的 roster 記 subGroup（群組代號）、subEmail（訂閱簿用的信箱）和訂閱欄位。
===================================================================== */

/* 群組成員的學生代號開頭。日誌（cadadiaunosminutos 的 portal-publish.js）靠它跳過、不清掉，兩邊要一樣。 */
var GRP_SID_PREFIX = 'grp_';

/* [功能代號, 後台顯示的名字, 新群組預設開不開] */
var GRP_FEATURES = [
  ['lessons', '上課行事曆、堂數、付費', false],
  ['log', '上課紀錄、教材', false],
  ['hw', '作業', true],
  ['learn', '複習、我的能力和測驗', true],
  ['board', '公布欄', true],
  ['wall', '留言板（跟其他學生互相看得到名字和留言）', false],
  ['dm', '私訊', true],
  ['sv', '問卷', true],
  ['nud', '彈跳視窗', true],
  ['game', '小遊戲按鈕', true],
  ['res', '免費資源按鈕（雲端硬碟資料夾）', false]
];

function grpDefaults() {
  var on = {};
  GRP_FEATURES.forEach(function (f) { on[f[0]] = f[2]; });
  return on;
}

/* config/groups 的內容 → [{ id, name, on, createdAt }]，建立順序排列 */
function grpList(cfg) {
  var list = (cfg && cfg.list) || {};
  return Object.keys(list).map(function (id) {
    var g = list[id] || {};
    return { id: id, name: String(g.name || ''), on: Object.assign(grpDefaults(), g.on || {}), createdAt: g.createdAt || 0, sub: g.sub || null };
  }).sort(function (a, b) { return a.createdAt - b.createdAt || (a.id < b.id ? -1 : 1); });
}

/* 這位學生（所屬群組 gid）能不能用某個功能。沒有群組＝全部可以；群組讀不到＝照預設值 */
function grpOn(cfg, gid, key) {
  if (!gid) return true;
  var g = cfg && cfg.list && cfg.list[gid], on = g && g.on;
  if (on && typeof on[key] === 'boolean') return on[key];
  var d = grpDefaults();
  return d[key] !== false;
}

/* 有訂閱這個群組的一對一學生（含已停課的，連結還在） */
function grpLinkedSids(gid, students, roster) {
  return Object.keys(students || {}).filter(function (sid) { return !students[sid].group && ((roster || {})[sid] || {}).subGroup === gid; });
}
/* 全群組發作業時要不要算進去：訂閱到期就不算；還沒同步過（沒有到期日）算 */
function grpSubActive(r, today) { return !(r || {}).subExpires || r.subExpires > today; }

/* 整個停用（名單上不列、不能發東西）：封存了，而且不是「還在訂閱群組的一對一學生」 */
function grpGone(s, r, today) {
  if (!s || !s.archived) return !s;
  return !(!s.group && r && r.subGroup && grpSubActive(r, today));
}

/* 一對一停課、但連著群組的學生，學生頁能看什麼：舊資料都留著；課表堂數收起來；
   訂閱還有效才有群組的新內容（照群組的功能開關） */
function grpAlumFeat(cfg, r, today, key) {
  if (key === 'lessons') return false;
  if (key === 'log' || key === 'hw' || key === 'learn' || key === 'sv') return true;
  return grpSubActive(r, today) && grpOn(cfg, r.subGroup, key);
}

/* 連一對一時，兩邊的單字清單合起來（to 原有的優先） */
function grpMergeLists(from, to) {
  if (!from) return to || null;
  if (!to) return from;
  var key = function (x) { return String((x && (x.zh || x.name || x.p)) || (typeof x === 'string' ? x : JSON.stringify(x))); };
  var join = function (a, b) {
    var seen = {}, out = [];
    (a || []).concat(b || []).forEach(function (x) { var k = key(x); if (!seen[k]) { seen[k] = 1; out.push(x); } });
    return out;
  };
  var r = Object.assign({}, from, to);
  ['words', 'hideW', 'points', 'hideP'].forEach(function (k) { r[k] = join(to[k], from[k]); });
  return r;
}

/* 把群組成員那一筆（rFrom）接到一對一學生（rTo）。登入信箱以一對一原本的為主；
   訂閱用信箱以群組那一筆的為主。兩邊都沒有信箱 → null。 */
function grpLinkFields(rFrom, rTo, gid) {
  var norm = function (e) { return String(e || '').trim().toLowerCase(); };
  var a = rFrom || {}, b = rTo || {}, login = norm(b.email) || norm(a.email);
  if (!login) return null;
  var r = Object.assign({}, b, { email: login, subGroup: gid, subEmail: norm(a.email) || login });
  ['subExpires', 'subPlan', 'subLevel', 'subWa'].forEach(function (k) { if (a[k]) r[k] = a[k]; });
  return r;
}

/* 這個信箱是誰在用（登入信箱或訂閱簿信箱都算） */
function grpEmailOwner(roster, email, exceptSid) {
  return Object.keys(roster || {}).find(function (k) { var r = roster[k]; return k !== exceptSid && (r.email === email || r.subEmail === email); });
}

function grpNewId(prefix, now, rnd) {
  return prefix + (now || Date.now()).toString(36) + Math.floor((rnd || Math.random)() * 1679616).toString(36);
}

/* ───────── 訂閱群組簿 → 學生群組：比對出要做哪些事（純計算，不讀寫任何東西） ─────────
   subMembers：訂閱簿的 sub_members；subIds：勾選的訂閱群組；today：台灣日期 YYYY-MM-DD；gid：學生日誌的群組。
   以電子郵件比對。到期日當天不算有效（跟訂閱簿一樣）。 */
function grpSubPlan(o) {
  var norm = function (e) { return String(e || '').trim().toLowerCase(); };
  var live = function (m) { return !m.archived && /^\d{4}-\d{2}-\d{2}$/.test(m.expiresAt || '') && m.expiresAt > o.today; };
  var chosen = {}, other = {}, by = {}, plan = { add: [], attach: [], restore: [], stop: [], update: [], noEmail: [], taken: [], notInSub: [] };
  var names = {};
  (o.subGroups || []).forEach(function (g) { names[g.id] = String(g.name || ''); });
  (o.subIds || []).forEach(function (id) { chosen[id] = 1; });
  (o.subMembers || []).forEach(function (m) {
    var email = norm(m.email);
    if (!chosen[m.groupId]) { if (email && live(m)) other[email] = 1; return; }
    if (!email) { if (live(m)) plan.noEmail.push(String(m.name || '')); return; }
    var x = { name: String(m.name || '').trim() || email, email: email, expires: String(m.expiresAt || ''), live: live(m),
      plan: String(m.plan || ''), level: /vip/i.test((names[m.groupId] || '')) ? 'vip' : 'basic', wa: String(m.whatsapp || '').trim().slice(0, 30) }, p = by[email];
    if (!p || (x.live && !p.live) || (x.live === p.live && x.expires > p.expires)) by[email] = x;
  });
  var owner = {};
  Object.keys(o.roster || {}).forEach(function (sid) { var e = norm(o.roster[sid].email); if (e) owner[e] = sid; });
  Object.keys(o.roster || {}).forEach(function (sid) { var e = norm(o.roster[sid].subEmail); if (e) owner[e] = sid; });
  Object.keys(by).forEach(function (email) {
    var x = by[email], sid = owner[email];
    var info = { expires: x.expires, plan: x.plan, level: x.level, wa: x.wa };
    var s = (o.students || {})[sid], r = (o.roster || {})[sid] || {};
    if (s && !s.group && r.subGroup === o.gid) {   // 已經連好的一對一學生：只更新訂閱資訊，絕不停用
      if (!x.live && info.expires > o.today) info.expires = o.today;   // 在訂閱簿提早封存
      plan.update.push(Object.assign({ sid: sid, name: s.name, email: email }, info)); return;
    }
    if (!x.live) return;
    if (!sid) { plan.add.push(Object.assign({ name: x.name, email: email }, info)); return; }
    if (s && !s.group && !r.subGroup) { plan.attach.push(Object.assign({ sid: sid, name: s.name, email: email }, info)); return; }
    if (!s || s.group !== o.gid) { plan.taken.push({ name: x.name, email: email, who: s ? s.name : '另一位學生' }); return; }
    (s.archived ? plan.restore : plan.update).push(Object.assign({ sid: sid, name: s.name, email: email }, info));
  });
  Object.keys(o.students || {}).forEach(function (sid) {
    var s = o.students[sid], r = (o.roster || {})[sid] || {}, email = norm(r.email);
    if (s.group !== o.gid || s.archived) return;
    var x = email && by[email];
    if (x && x.live) return;
    if (x) plan.stop.push({ sid: sid, name: s.name, email: email, expires: x.expires, why: other[email] ? '別的訂閱群組還有效' : '已到期或封存', check: !other[email] });
    else if (r.subExpires) plan.stop.push({ sid: sid, name: s.name, email: email, expires: r.subExpires, why: '訂閱簿裡找不到了', check: false });
    else plan.notInSub.push({ sid: sid, name: s.name, email: email });
  });
  return plan;
}

/* ───────── 訂閱資訊：存在 roster（學生只讀得到自己那一份） ───────── */
function grpSubFields(a) { return { subExpires: a.expires, subPlan: a.plan, subLevel: a.level, subWa: a.wa }; }
function grpSubChanged(r, a) {
  var f = grpSubFields(a);
  return Object.keys(f).some(function (k) { return String((r || {})[k] || '') !== String(f[k] || ''); });
}
var GRP_SUB_TEXT = {
  es: { title: 'Tu suscripción', vip: 'Grupo VIP', basic: 'Grupo básico', monthly: 'Plan mensual', bimonthly: 'Plan de 2 meses', quarterly: 'Plan de 3 meses', until: 'Válida hasta el {d}', left: 'Quedan {n} días', today: 'Hoy es el último día', over: 'Tu suscripción terminó. Si ya renovaste, se actualizará pronto.', renew: 'Renovar' },
  en: { title: 'Your subscription', vip: 'VIP group', basic: 'Basic group', monthly: 'Monthly plan', bimonthly: '2-month plan', quarterly: '3-month plan', until: 'Valid through {d}', left: '{n} days left', today: 'Today is the last day', over: 'Your subscription has ended. If you already renewed, this will update soon.', renew: 'Renew' },
  tc: { title: '你的訂閱', vip: 'VIP 群組', basic: '基礎群組', monthly: '月訂方案', bimonthly: '雙月方案', quarterly: '季訂方案', until: '最後有效日 {d}', left: '剩 {n} 天', today: '今天是最後一天', over: '訂閱已經到期。如果你已經續訂，這裡很快會更新。', renew: '續訂' },
  sc: { title: '你的订阅', vip: 'VIP 群组', basic: '基础群组', monthly: '月订方案', bimonthly: '双月方案', quarterly: '季订方案', until: '最后有效日 {d}', left: '剩 {n} 天', today: '今天是最后一天', over: '订阅已经到期。如果你已经续订，这里很快会更新。', renew: '续订' }
};
var GRP_RENEW_URL = 'https://wangchiapin.github.io/subscription/';
var GRP_RENEW_DAYS = 7;
/* 訂閱簿的到期日當天不算有效，所以「最後有效日」是前一天；剩幾天＝到期日 − 今天（跟訂閱簿顯示的一樣） */
function grpSubView(r, today) {
  var m = /^(\d{4})-(\d{2})-(\d{2})$/.exec(String((r || {}).subExpires || ''));
  if (!m) return null;
  var end = Date.UTC(+m[1], +m[2] - 1, +m[3]), t = Date.parse(today + 'T00:00:00Z');
  return { last: new Date(end - 86400000).toISOString().slice(0, 10), days: Math.round((end - t) / 86400000), plan: r.subPlan || '', level: r.subLevel || '', wa: r.subWa || '' };
}
var grpToday = function () { return new Intl.DateTimeFormat('en-CA', { timeZone: 'Asia/Taipei', year: 'numeric', month: '2-digit', day: '2-digit' }).format(new Date()); };
