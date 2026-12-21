/* 年度回顧：老師在後台替一對一學生打開（roster 文件的 recap: { year, on }），學生首頁才會出現卡片。
   數字全部在學生頁現算，不另外存。recapData 是純計算（tests/run.js 有測）。 */
var RECAP_YEAR = 2026;
function recapYearOf(ms) { return ms ? new Date(+ms + 8 * 3600000).getUTCFullYear() : 0; }   // 台灣時間的年份
function recapData(o) {
  var y = o.year || RECAP_YEAR, s = o.student || {}, pre = y + '-';
  var rows = (Array.isArray(s.log) ? s.log : []).filter(function (r) { return r && /^\d{4}-\d{2}-\d{2}$/.test(r.d || '') && r.d.indexOf(pre) === 0 && String(r.p || '').trim(); })
    .map(function (r) { return { d: r.d, p: String(r.p).trim() }; })
    .sort(function (a, b) { return a.d < b.d ? -1 : a.d > b.d ? 1 : 0; });
  var months = {}, best = 0, bestN = 0;
  rows.forEach(function (r) { var m = +r.d.slice(5, 7); months[m] = (months[m] || 0) + 1; if (months[m] > bestN) { bestN = months[m]; best = m; } });
  var tot = learnTotals(o.hwDocs || {}, o.list || null);
  var inYear = function (x) { return recapYearOf(x.t) === y; };
  var words = tot.words.filter(inYear);
  var done = 0, todo = 0;
  Object.keys(o.hwDocs || {}).forEach(function (id) {
    var d = o.hwDocs[id];
    if (!d || recapYearOf(d.assignedAt || d.submittedAt) !== y) return;
    if (d.status === 'submitted' || d.status === 'graded') done++; else todo++;
  });
  var test = null;
  (o.placements || []).forEach(function (p) { if (p && recapYearOf(p.ts) === y && (!test || p.ts > test.ts)) test = p; });
  var first = rows[0], last = rows[rows.length - 1];
  return {
    year: y, name: s.name || '', lessons: rows.length, bestMonth: best,
    words: words.length, sample: words.slice(0, 3).map(function (w) { return w.zh; }),
    points: tot.points.filter(inYear).length,
    first: rows.length > 1 && first.d !== last.d ? first : null, last: rows.length > 1 && first.d !== last.d ? last : null,
    done: done, todo: todo, test: test, testKnown: Array.isArray(o.placements)
  };
}
var RECAP_TEXT = {
  es: { card: 'Tu {y} en chino', cardSub: 'Mira todo lo que hiciste este año', open: 'Ver', close: 'Cerrar', next: 'Siguiente', again: 'Ver otra vez', back: 'Atrás', loading: 'Preparando tu año…', err: 'No se pudo cargar. Inténtalo otra vez.',
    k1: 'Tu año en chino', t1: '{n},\neste fue tu {y}\nen chino',
    k2: 'Tus clases', u2: ['clase', 'clases'], s2: 'Tu mes más activo: {m}',
    k3: 'Lo que aprendiste', u3: ['palabra', 'palabras'], s3: ['y {n} punto de gramática', 'y {n} puntos de gramática'],
    k4: 'Mira cuánto avanzaste',
    k5: 'Tus tareas', u5: ['tarea completada', 'tareas completadas'], s5: ['{n} sin completar', '{n} sin completar'], all5: '¡Las completaste todas!', none5: 'Este año\nno tuviste tareas aquí',
    k6: 'Tu prueba de nivel', u6: 'tu último resultado', s6: '{r} de {t} correctas', none6: 'Este año no hiciste\nla prueba de nivel',
    k7: 'Ben quiere decirte', t7: '¡Este año\nte has esforzado mucho!\n¡Sigue así\nel próximo año!',
    k8: 'Mi {y} en chino', r1: ['{n} clase', '{n} clases'], r2: ['{n} palabra', '{n} palabras'], r3: ['{n} punto de gramática', '{n} puntos de gramática'], r4: 'Tareas\n{a} hechas, {b} sin hacer', r5: 'Nivel: {l}', r5n: 'Prueba de nivel: no' },
  en: { card: 'Your {y} in Chinese', cardSub: 'See everything you did this year', open: 'Open', close: 'Close', next: 'Next', again: 'Watch again', back: 'Back', loading: 'Getting your year ready…', err: "Couldn't load. Try again.",
    k1: 'Your year in Chinese', t1: '{n},\nthis was your {y}\nin Chinese',
    k2: 'Your classes', u2: ['class', 'classes'], s2: 'Your busiest month: {m}',
    k3: 'What you learned', u3: ['word', 'words'], s3: ['and {n} grammar point', 'and {n} grammar points'],
    k4: 'Look how far you came',
    k5: 'Your homework', u5: ['assignment completed', 'assignments completed'], s5: ['{n} not completed', '{n} not completed'], all5: 'You completed all of them!', none5: 'You had no homework\nhere this year',
    k6: 'Your placement test', u6: 'your latest result', s6: '{r} of {t} correct', none6: "You didn't take\nthe placement test\nthis year",
    k7: 'Ben wants to tell you', t7: 'You worked\nreally hard this year!\nKeep it up\nnext year!',
    k8: 'My {y} in Chinese', r1: ['{n} class', '{n} classes'], r2: ['{n} word', '{n} words'], r3: ['{n} grammar point', '{n} grammar points'], r4: 'Homework\n{a} done, {b} not done', r5: 'Level: {l}', r5n: 'Placement test: not taken' },
  tc: { card: '你的 {y} 中文回顧', cardSub: '看看你今年完成了什麼', open: '看', close: '關閉', next: '下一頁', again: '再看一次', back: '上一頁', loading: '正在準備你的一年…', err: '讀取失敗，請再試一次。',
    k1: '你的中文這一年', t1: '{n}，\n這是你的 {y}\n中文回顧',
    k2: '你的課', u2: ['堂課', '堂課'], s2: '上課最多的月份：{m}',
    k3: '你學到的', u3: ['個單字', '個單字'], s3: ['還有 {n} 個語法點', '還有 {n} 個語法點'],
    k4: '看看你進步了多少',
    k5: '你的作業', u5: ['份作業完成', '份作業完成'], s5: ['{n} 份沒完成', '{n} 份沒完成'], all5: '你全部都完成了！', none5: '今年\n你在這裡沒有作業',
    k6: '你的分級測驗', u6: '你最近一次的結果', s6: '答對 {r}／{t} 題', none6: '今年你沒有做\n分級測驗',
    k7: 'Ben 想跟你說', t7: '今年\n你很努力！\n明年\n也繼續加油！',
    k8: '我的 {y} 中文回顧', r1: ['{n} 堂課', '{n} 堂課'], r2: ['{n} 個單字', '{n} 個單字'], r3: ['{n} 個語法點', '{n} 個語法點'], r4: '作業\n完成 {a} 份，沒完成 {b} 份', r5: '程度：{l}', r5n: '分級測驗：沒有做' },
  sc: { card: '你的 {y} 中文回顾', cardSub: '看看你今年完成了什么', open: '看', close: '关闭', next: '下一页', again: '再看一次', back: '上一页', loading: '正在准备你的一年…', err: '读取失败，请再试一次。',
    k1: '你的中文这一年', t1: '{n}，\n这是你的 {y}\n中文回顾',
    k2: '你的课', u2: ['堂课', '堂课'], s2: '上课最多的月份：{m}',
    k3: '你学到的', u3: ['个单字', '个单字'], s3: ['还有 {n} 个语法点', '还有 {n} 个语法点'],
    k4: '看看你进步了多少',
    k5: '你的作业', u5: ['份作业完成', '份作业完成'], s5: ['{n} 份没完成', '{n} 份没完成'], all5: '你全部都完成了！', none5: '今年\n你在这里没有作业',
    k6: '你的分级测验', u6: '你最近一次的结果', s6: '答对 {r}／{t} 题', none6: '今年你没有做\n分级测验',
    k7: 'Ben 想跟你说', t7: '今年\n你很努力！\n明年\n也继续加油！',
    k8: '我的 {y} 中文回顾', r1: ['{n} 堂课', '{n} 堂课'], r2: ['{n} 个单字', '{n} 个单字'], r3: ['{n} 个语法点', '{n} 个语法点'], r4: '作业\n完成 {a} 份，没完成 {b} 份', r5: '程度：{l}', r5n: '分级测验：没有做' }
};
/* 每一頁的 Q 版 Ben 和煙火發數（0 = 沒有煙火） */
var RECAP_BEN = { k1: ['hello', 4], k2: ['proud', 0], k3: ['nod', 0], k4: ['think', 0], k5: ['cheer', 0], k6: ['proud', 3], k7: ['thanks', 7], k8: ['party', 12] };
function recapFill(s, p) {
  if (Array.isArray(s)) s = s[p && p.n === 1 ? 0 : 1];
  return String(s).replace(/\{(\w+)\}/g, function (m, k) { return p && p[k] != null ? p[k] : m; });
}
/* 回傳每一頁的 HTML。沒有資料的頁（沒上課紀錄、沒單字）會跳過；作業和測驗一定有一頁。
   esc：一般文字；zh：中文內容（跟著學生的繁／簡設定） */
function recapPages(d, lang, esc, zh) {
  var t = RECAP_TEXT[lang] || RECAP_TEXT.es;
  var T = function (k, p) { return esc(recapFill(t[k], p)); };
  var mon = function (m) { return lang === 'tc' || lang === 'sc' ? m + '月' : new Intl.DateTimeFormat(lang === 'en' ? 'en' : 'es', { month: 'long', timeZone: 'UTC' }).format(Date.UTC(2026, m - 1, 15)); };
  var lab = function (k, p) { return '<img class="rc-ben" alt="" data-fw="' + RECAP_BEN[k][1] + '" src="recap-img/' + RECAP_BEN[k][0] + '.webp"><div class="rc-lab">' + T(k, p) + '</div>'; };
  var big = function (n) { return '<div class="rc-big">' + esc(n) + '</div>'; };
  var sub = function (x) { return '<div class="rc-sub">' + x + '</div>'; };
  var out = [lab('k1') + '<div class="rc-title">' + T('t1', { n: d.name, y: d.year }) + '</div>'];
  if (d.lessons) out.push(lab('k2') + big(d.lessons) + '<div class="rc-unit">' + T('u2', { n: d.lessons }) + '</div>' + sub(T('s2', { m: mon(d.bestMonth) })));
  if (d.words || d.points) out.push(lab('k3') + big(d.words) + '<div class="rc-unit">' + T('u3', { n: d.words }) + '</div>' + (d.points ? sub(T('s3', { n: d.points })) : '') + (d.sample.length ? '<div class="rc-words">' + d.sample.map(function (w) { return '<span>' + zh(w) + '</span>'; }).join('') + '</div>' : ''));
  if (d.first) out.push(lab('k4') + sub(esc(mon(+d.first.d.slice(5, 7)))) + '<div class="rc-log">' + zh(d.first.p) + '</div><div class="rc-line"></div>' + sub(esc(mon(+d.last.d.slice(5, 7)))) + '<div class="rc-log rc-now">' + zh(d.last.p) + '</div>');
  out.push(lab('k5') + (d.done + d.todo ? big(d.done) + '<div class="rc-unit">' + T('u5', { n: d.done }) + '</div>' + sub(d.todo ? T('s5', { n: d.todo }) : T('all5')) : '<div class="rc-msg">' + T('none5') + '</div>'));
  if (d.testKnown) out.push(lab('k6') + (d.test ? big(d.test.cefr || '—') + '<div class="rc-unit">' + T('u6') + '</div>' + sub(esc(mon(new Date(d.test.ts + 8 * 3600000).getUTCMonth() + 1)) + ' · ' + T('s6', { r: d.test.right, t: d.test.total })) : '<div class="rc-msg">' + T('none6') + '</div>'));
  out.push(lab('k7') + '<div class="rc-msg rc-pre">' + T('t7') + '</div>' + sub('— Ben'));
  var rows = [];
  if (d.lessons) rows.push(T('r1', { n: d.lessons }));
  if (d.words) rows.push(T('r2', { n: d.words }));
  if (d.points) rows.push(T('r3', { n: d.points }));
  if (d.done + d.todo) rows.push(T('r4', { a: d.done, b: d.todo }));
  if (d.testKnown) rows.push(d.test ? T('r5', { l: d.test.cefr || '—' }) : T('r5n'));
  out.push(lab('k8', { y: d.year }) + '<div class="rc-card"><div class="rc-name">' + esc(d.name) + '</div>' + rows.map(function (r) { return '<div>' + r + '</div>'; }).join('') + '<div class="rc-ig">@cadadiaunosminutos_ben_chino</div></div>');
  return out;
}
