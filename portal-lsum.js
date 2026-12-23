/* =====================================================================
   Diario de chino · 「課後摘要」共用程式（純計算，不碰網頁和 Firebase；tests/run.js 會單獨測）

   存放位置：portal/{老師uid}/students/{學生代號}/lessonSums/{id}
     id：從作業發出去的，用「作業代號」（同一份作業再發給同一位學生，只會更新那一份，不會變兩份）；手動新增的是 m + 時間。
   一份摘要的格式（不放 undefined，Firestore 不接受）：
     { v:1, date:'2026-12-21', wid:'作業代號（手動新增的沒有這欄）', points:[{ n:'把字句', ex:[{ zh, es, en }] }], vocab:[{ zh, es, en }], createdAt, updatedAt }
   內容來源：發給學生那一刻，從這份作業取（文法點、單字），例句來自練習單產生器貼回時一起帶來的 recap（簡報上的原句）。
   需要先載入 portal-nudge.js（用到 nudSplitPoints）。
===================================================================== */

var LSUM_I18N = {
  es: { sumHide: 'Ocultar', sumShow: 'Mostrar', sumTitle: 'Resumen de la última clase', sumTitleOld: 'Resumen de la clase', sumPoints: 'Gramática', sumWords: 'Palabras', sumPrev: '‹ Clase anterior', sumNext: 'Clase siguiente ›', sumCount: '{i} de {n}', sumNoEx: 'Sin ejemplos', tHw: 'Tareas', hwEmpty: 'No tienes tareas por ahora.', hwRemind: 'Tienes {n} tarea(s) por entregar', hwGraded: 'Ya corregimos {n} tarea(s) tuya(s)', hwRemindGo: 'Ver tareas', speak: 'Escuchar' },
  en: { sumHide: 'Hide', sumShow: 'Show', sumTitle: 'Last class summary', sumTitleOld: 'Class summary', sumPoints: 'Grammar', sumWords: 'Words', sumPrev: '‹ Earlier class', sumNext: 'Later class ›', sumCount: '{i} of {n}', sumNoEx: 'No examples', tHw: 'Homework', hwEmpty: 'No homework right now.', hwRemind: 'You have {n} homework item(s) to submit', hwGraded: '{n} homework item(s) graded', hwRemindGo: 'See homework', speak: 'Listen' },
  tc: { sumHide: '收合', sumShow: '展開', sumTitle: '最近一堂課摘要', sumTitleOld: '課堂摘要', sumPoints: '文法', sumWords: '單字', sumPrev: '‹ 前一堂', sumNext: '後一堂 ›', sumCount: '第 {i} 筆，共 {n} 筆', sumNoEx: '沒有例句', tHw: '作業', hwEmpty: '目前沒有作業。', hwRemind: '你有 {n} 份作業還沒交', hwGraded: '老師批改好了 {n} 份作業', hwRemindGo: '看作業', speak: '播放' },
  sc: { sumHide: '收合', sumShow: '展开', sumTitle: '最近一堂课摘要', sumTitleOld: '课堂摘要', sumPoints: '文法', sumWords: '单字', sumPrev: '‹ 前一堂', sumNext: '后一堂 ›', sumCount: '第 {i} 笔，共 {n} 笔', sumNoEx: '没有例句', tHw: '作业', hwEmpty: '目前没有作业。', hwRemind: '你有 {n} 份作业还没交', hwGraded: '老师批改好了 {n} 份作业', hwRemindGo: '看作业', speak: '播放' }
};
function lsumT(lang, k, p) {
  var s = (LSUM_I18N[lang] || LSUM_I18N.es)[k];
  if (s == null) s = LSUM_I18N.es[k];
  s = String(s == null ? k : s);
  if (p) Object.keys(p).forEach(function (x) { s = s.split('{' + x + '}').join(p[x]); });
  return s;
}

var LSUM_MAX = { points: 12, ex: 8, vocab: 60, text: 200 };
var lsumStr = function (x) { return String(x == null ? '' : x).replace(/\s+/g, ' ').trim().slice(0, LSUM_MAX.text); };
var lsumIsDate = function (s) { return /^\d{4}-\d{2}-\d{2}$/.test(String(s || '')); };

function lsumEx(e) { return { zh: lsumStr(e && e.zh), es: lsumStr(e && e.es), en: lsumStr(e && e.en) }; }
function lsumWord(v) { return lsumEx(v); }

/* 整理成可以存的樣子：去掉空的、限制數量和長度。一個文法點都沒有、單字也沒有就回 null */
function lsumClean(raw) {
  var r = raw || {};
  var pts = (Array.isArray(r.points) ? r.points : []).map(function (p) {
    return { n: lsumStr(p && p.n), ex: (Array.isArray(p && p.ex) ? p.ex : []).map(lsumEx).filter(function (e) { return e.zh; }).slice(0, LSUM_MAX.ex) };
  }).filter(function (p) { return p.n; }).slice(0, LSUM_MAX.points);
  var voc = (Array.isArray(r.vocab) ? r.vocab : []).map(lsumWord).filter(function (v) { return v.zh; }).slice(0, LSUM_MAX.vocab);
  if (!pts.length && !voc.length) return null;
  return { points: pts, vocab: voc };
}

/* 發給學生的那一刻：從「學生那份作業」(hd) 和練習單內容 (st，含產生器帶來的 recap) 做出一份摘要。內容是空的就回 null。 */
function lsumBuild(hd, st, dateIso, now, wid) {
  var names = nudSplitPoints(hd && hd.grammar);
  var recap = Array.isArray(st && st.recap) ? st.recap : [];
  var byName = {};
  recap.forEach(function (r) { var k = lsumStr(r && r.point); if (k) byName[k] = (byName[k] || []).concat(Array.isArray(r.examples) ? r.examples : []); });
  var points = names.map(function (n) { var k = lsumStr(n); var ex = byName[k] || []; delete byName[k]; return { n: n, ex: ex }; });
  Object.keys(byName).forEach(function (k) { points.push({ n: k, ex: byName[k] }); });   // 例句的語法點名稱對不上作業的，也留著，名稱照 AI 給的
  var c = lsumClean({ points: points, vocab: hd && hd.vocab });
  if (!c) return null;
  var doc = { v: 1, date: lsumIsDate(dateIso) ? dateIso : '', points: c.points, vocab: c.vocab, createdAt: now, updatedAt: now };
  if (wid) doc.wid = String(wid);
  return doc;
}

/* 手動新增：文字格式
   文法欄：「# 語法點名稱」開頭的行是語法點；底下的行是例句，用「｜」（或 | 或 Tab）隔開：中文｜西文｜英文（英文可以不寫）。
           沒有 # 也沒有分隔線的行，也當成語法點名稱。
   單字欄：每行  字｜西文｜英文 */
function lsumSplit(line) { return String(line).split(/\s*[｜|\t]\s*/); }
function lsumParseManual(gText, vText) {
  var points = [], cur = null, errs = [];
  String(gText || '').split(/\r?\n/).forEach(function (ln, i) {
    var t = ln.trim(); if (!t) return;
    var head = /^[#＃]\s*/.test(t);
    if (head || !/[｜|\t]/.test(t)) { cur = { n: t.replace(/^[#＃]\s*/, ''), ex: [] }; points.push(cur); return; }
    var a = lsumSplit(t);
    if (!cur) { errs.push('第 ' + (i + 1) + ' 行是例句，但上面還沒有語法點名稱'); return; }
    cur.ex.push({ zh: a[0], es: a[1] || '', en: a[2] || '' });
  });
  var vocab = [];
  String(vText || '').split(/\r?\n/).forEach(function (ln) {
    var t = ln.trim(); if (!t) return;
    var a = lsumSplit(t); vocab.push({ zh: a[0], es: a[1] || '', en: a[2] || '' });
  });
  var c = lsumClean({ points: points, vocab: vocab });
  return { clean: c, errors: errs };
}

/* 學生頁用：{ id: doc } → 新的在前面的陣列（日期新→舊；同一天用建立時間）。壞掉的資料略過。 */
function lsumList(docs) {
  var out = [];
  Object.keys(docs || {}).forEach(function (id) {
    var d = docs[id]; if (!d || typeof d !== 'object') return;
    var c = lsumClean(d); if (!c) return;
    out.push({ id: id, date: lsumIsDate(d.date) ? d.date : '', points: c.points, vocab: c.vocab, t: +d.createdAt || 0 });
  });
  out.sort(function (a, b) { return a.date === b.date ? b.t - a.t : (a.date < b.date ? 1 : -1); });
  return out;
}
/* 例句／單字的意思：英文介面優先英文，沒有就退回西文 */
function lsumMean(x, lang) { return lang === 'en' && x && x.en ? x.en : (x && x.es) || (x && x.en) || ''; }
