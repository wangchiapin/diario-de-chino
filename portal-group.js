/* =====================================================================
   學生群組（例如「中文健身房」）：群組清單與功能開關
   純計算，不碰網頁和 Firebase；tests/run.js 會單獨測。學生頁和學生日誌管理後台都會載入。

   資料（都在 portal/{老師uid}/ 底下）：
   - config/groups   { list: { 群組代號: { name, on: { 功能: true/false }, createdAt } } }
   - students/{grp_…}  群組成員那一份：{ group: 群組代號, name, … }。由後台建立，日誌不會寫、也不能清掉。
   - roster/{grp_…}    跟一般學生一樣（電子郵件對照表）

   沒有群組的學生（日誌來的一對一學生）每個功能都是開的。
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
  ['game', '小遊戲按鈕', true]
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
    return { id: id, name: String(g.name || ''), on: Object.assign(grpDefaults(), g.on || {}), createdAt: g.createdAt || 0 };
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

function grpNewId(prefix, now, rnd) {
  return prefix + (now || Date.now()).toString(36) + Math.floor((rnd || Math.random)() * 1679616).toString(36);
}

/* ───────── 訂閱群組簿 → 學生群組：比對出要做哪些事（純計算，不讀寫任何東西） ─────────
   subMembers：訂閱簿的 sub_members；subIds：勾選的訂閱群組；today：台灣日期 YYYY-MM-DD；gid：學生日誌的群組。
   以電子郵件比對。到期日當天不算有效（跟訂閱簿一樣）。 */
function grpSubPlan(o) {
  var norm = function (e) { return String(e || '').trim().toLowerCase(); };
  var live = function (m) { return !m.archived && /^\d{4}-\d{2}-\d{2}$/.test(m.expiresAt || '') && m.expiresAt > o.today; };
  var chosen = {}, other = {}, by = {}, plan = { add: [], restore: [], stop: [], update: [], noEmail: [], taken: [], notInSub: [] };
  (o.subIds || []).forEach(function (id) { chosen[id] = 1; });
  (o.subMembers || []).forEach(function (m) {
    var email = norm(m.email);
    if (!chosen[m.groupId]) { if (email && live(m)) other[email] = 1; return; }
    if (!email) { if (live(m)) plan.noEmail.push(String(m.name || '')); return; }
    var x = { name: String(m.name || '').trim() || email, email: email, expires: String(m.expiresAt || ''), live: live(m) }, p = by[email];
    if (!p || (x.live && !p.live) || (x.live === p.live && x.expires > p.expires)) by[email] = x;
  });
  var owner = {};
  Object.keys(o.roster || {}).forEach(function (sid) { var e = norm(o.roster[sid].email); if (e) owner[e] = sid; });
  Object.keys(by).forEach(function (email) {
    var x = by[email], sid = owner[email];
    if (!x.live) return;
    if (!sid) { plan.add.push({ name: x.name, email: email, expires: x.expires }); return; }
    var s = (o.students || {})[sid];
    if (!s || s.group !== o.gid) { plan.taken.push({ name: x.name, email: email, who: s ? s.name : '另一位學生' }); return; }
    (s.archived ? plan.restore : plan.update).push({ sid: sid, name: s.name, email: email, expires: x.expires });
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
