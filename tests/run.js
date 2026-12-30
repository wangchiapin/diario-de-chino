/* Diario de chino：自動檢查（只要有 Node.js，不需要安裝任何東西）
   用法：在專案資料夾執行  node tests/run.js
   載入 portal-core.js，檢查台灣時間換算成學生當地時間（含夏令換季）、月曆、付費文字、三種語言文字齊全。 */
const fs = require('fs');
const path = require('path');
const vm = require('vm');
const assert = require('assert');

const root = path.join(__dirname, '..');
const ctx = vm.createContext({ Date, Intl, Math, Object, Array, String, Number, JSON, parseInt, isNaN });
vm.runInContext(fs.readFileSync(path.join(root, 'portal-core.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'vendor/opencc-t2cn.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-hw.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-nudge.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-learn.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-board.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-lsum.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-group.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-card.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-survey.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-pinyin.js'), 'utf8') + ';this.symToZhuyin = symToZhuyin;', ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-theme.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-journey.js'), 'utf8'), ctx);
vm.runInContext(fs.readFileSync(path.join(root, 'portal-activity.js'), 'utf8'), ctx);
const C = name => ctx[name];
const J = x => JSON.stringify(JSON.parse(JSON.stringify(x)));

let passed = 0, failed = 0;
function test(name, f) {
  try { f(); passed++; console.log('  ✓ ' + name); }
  catch (e) { failed++; console.log('  ✗ ' + name + '\n      ' + String(e.message).split('\n').join('\n      ')); }
}

console.log('\n時間換算（台灣時間 → 學生當地時間）');
test('墨西哥（無夏令）：台灣 10:00 → 前一天 20:00', () => {
  const v = C('pcLessonView')({ d: '2026-11-12', s: '10:00', e: '11:00', x: 0 }, 'America/Mexico_City');
  assert.strictEqual(J([v.localDate, v.localStart, v.localEnd, v.dayShift]), J(['2026-11-11', '20:00', '21:00', -1]));
});
test('台灣自己：時間不變、沒有日期差', () => {
  const v = C('pcLessonView')({ d: '2026-11-12', s: '10:00', e: '11:00', x: 0 }, 'Asia/Taipei');
  assert.strictEqual(J([v.localDate, v.localStart, v.dayShift]), J(['2026-11-12', '10:00', 0]));
});
test('西班牙馬德里：夏令（7月，UTC+2）與冬令（12月，UTC+1）各自正確', () => {
  const sum = C('pcLessonView')({ d: '2026-07-15', s: '20:00', e: '21:00' }, 'Europe/Madrid');
  const win = C('pcLessonView')({ d: '2026-12-15', s: '20:00', e: '21:00' }, 'Europe/Madrid');
  assert.strictEqual(sum.localStart, '14:00');   // 20:00 台灣 = 12:00 UTC = 14:00 夏令
  assert.strictEqual(win.localStart, '13:00');   // = 12:00 UTC = 13:00 冬令
});
test('美國紐約換季：11/1 冬令開始，前後兩週同樣的台灣時間，當地時間差一小時', () => {
  const before = C('pcLessonView')({ d: '2026-10-30', s: '21:00', e: '22:00' }, 'America/New_York');
  const after = C('pcLessonView')({ d: '2026-11-06', s: '21:00', e: '22:00' }, 'America/New_York');
  assert.strictEqual(before.localStart, '09:00');   // 夏令 UTC-4：13:00 UTC → 09:00
  assert.strictEqual(after.localStart, '08:00');    // 冬令 UTC-5：13:00 UTC → 08:00
});
test('台灣早上的課，在美洲是前一天晚上；在西班牙是同一天', () => {
  assert.strictEqual(C('pcLessonView')({ d: '2026-11-12', s: '03:00', e: '04:00' }, 'America/Bogota').localDate, '2026-11-11');
  assert.strictEqual(C('pcLessonView')({ d: '2026-11-12', s: '20:00', e: '21:00' }, 'Europe/Madrid').localDate, '2026-11-12');
});
test('時區名稱打錯不會當掉，退回台灣時間', () => {
  const v = C('pcLessonView')({ d: '2026-11-12', s: '10:00', e: '11:00' }, 'Nowhere/Land');
  assert.strictEqual(v.localStart, '10:00');
});
test('整天行程：沒有時間，算沒上課', () => {
  const v = C('pcLessonView')({ d: '2026-11-12', s: '', e: '', x: 1 }, 'America/Mexico_City');
  assert.strictEqual(J([v.allDay, v.localDate, v.localStart]), J([true, '2026-11-12', '']));
  assert.strictEqual(C('pcStatus')(v, 0), 'off');
});

console.log('\n狀態、下一堂、月曆');
const now = C('pcTwToUtcMs')('2026-11-12', '10:30');   // 台灣 11/12 10:30
test('已上完／正在上／還沒上／請假', () => {
  const st = l => C('pcStatus')(C('pcLessonView')(l, 'Asia/Taipei'), now);
  assert.strictEqual(st({ d: '2026-11-12', s: '09:00', e: '10:00', x: 0 }), 'done');
  assert.strictEqual(st({ d: '2026-11-12', s: '10:00', e: '11:00', x: 0 }), 'now');
  assert.strictEqual(st({ d: '2026-11-12', s: '11:00', e: '12:00', x: 0 }), 'upcoming');
  assert.strictEqual(st({ d: '2026-11-13', s: '10:00', e: '11:00', x: 1 }), 'off');
});
test('下一堂：跳過請假的、已結束的，取最早的', () => {
  const lessons = [
    { d: '2026-11-12', s: '09:00', e: '10:00', x: 0 }, { d: '2026-11-13', s: '10:00', e: '11:00', x: 1 },
    { d: '2026-11-15', s: '10:00', e: '11:00', x: 0 }, { d: '2026-11-14', s: '10:00', e: '11:00', x: 0 }];
  assert.strictEqual(C('pcNextLesson')(lessons, 'Asia/Taipei', now).twDate, '2026-11-14');
  assert.strictEqual(C('pcNextLesson')([], 'Asia/Taipei', now), null);
});
test('依當地日期分組：同一天兩堂依時間排序', () => {
  const g = C('pcGroupByLocalDate')([{ d: '2026-11-12', s: '12:00', e: '13:00', x: 0 }, { d: '2026-11-12', s: '09:00', e: '10:00', x: 0 }], 'Asia/Taipei');
  assert.strictEqual(J(g['2026-11-12'].map(v => v.localStart)), J(['09:00', '12:00']));
});
test('月曆：2026 年 11 月，週一開頭、42 格、11/1 是週日所以排在第 7 格', () => {
  const cells = C('pcMonthGrid')(2026, 11);
  assert.strictEqual(cells.length, 42);
  assert.strictEqual(cells[0].date, '2026-10-26');
  assert.strictEqual(cells[6].date, '2026-11-01'); assert.strictEqual(cells[6].inMonth, true);
  assert.strictEqual(cells[0].inMonth, false);
});
test('日期加減與天數差：跨月、跨年', () => {
  assert.strictEqual(C('pcIsoAdd')('2026-12-31', 1), '2027-01-01');
  assert.strictEqual(C('pcDaysBetween')('2026-11-01', '2026-11-12'), 11);
});

console.log('\n付費文字與語言');
test('包堂顯示剩幾堂；單堂付費只顯示單堂付費；沒設定不顯示', () => {
  assert.strictEqual(J(C('pcPayLine')({ pay: 'package', remaining: 3 }, 'tc')), J({ label: '剩餘堂數', value: '3 堂' }));
  assert.strictEqual(J(C('pcPayLine')({ pay: 'single', remaining: null }, 'tc')), J({ label: '付費', value: '單堂付費' }));
  assert.strictEqual(C('pcPayLine')({ pay: '', remaining: null }, 'tc'), null);
  assert.strictEqual(C('pcPayLine')({ pay: 'package', remaining: -1 }, 'es').value, '0 clases');   // 超堂不顯示負數
});
test('瀏覽器語言判斷', () => {
  assert.strictEqual(C('pcDetectLang')('es-MX'), 'es'); assert.strictEqual(C('pcDetectLang')('zh-TW'), 'tc');
  assert.strictEqual(C('pcDetectLang')('zh-CN'), 'sc'); assert.strictEqual(C('pcDetectLang')('en-US'), 'en');
  assert.strictEqual(C('pcDetectLang')('pt-BR'), 'es'); assert.strictEqual(C('pcDetectLang')('fr'), 'es');
});
test('英文介面文字：每個 key 都有英文，英文單字意思優先、沒填就退回西文', () => {
  const I = C('PC_I18N');
  Object.keys(I.es).forEach(k => assert.ok(I.en[k], 'core en 缺 ' + k));
  assert.strictEqual(C('pcT')('en', 'hwTitle'), 'Homework');
  const LI = C('LEARN_I18N'); Object.keys(LI.es).forEach(k => assert.ok(LI.en[k], 'learn en 缺 ' + k));
  const BI = C('BOARD_I18N'); Object.keys(BI.es).forEach(k => assert.ok(BI.en[k], 'board en 缺 ' + k));
  assert.strictEqual(C('learnMean')({ es: 'agua', en: 'water' }, 'en'), 'water');
  assert.strictEqual(C('learnMean')({ es: 'agua' }, 'en'), 'agua');
  assert.strictEqual(C('learnMean')({ es: 'agua', en: 'water' }, 'es'), 'agua');
  const T = C('learnTotals')({}, { words: [{ zh: '水', py: 'shuǐ', es: 'agua', en: 'water' }] });
  assert.strictEqual(T.words[0].en, 'water');
  assert.strictEqual(C('nudSpan')('2024-01-05', '2026-11-17', 'en'), '2 years and 10 months');
  const pool = { words: [{ zh: '水', es: 'agua', en: 'water' }], points: [] };
  const qEn = C('nudMakeQuestion')(pool, 'en', () => 0), qEs = C('nudMakeQuestion')(pool, 'es', () => 0);
  assert.ok(/water/.test(qEn.text) && !/agua/.test(qEn.text), qEn.text);
  assert.ok(/agua/.test(qEs.text), qEs.text);
});
test('三種語言的文字一個都沒少', () => {
  const keys = k => Object.keys(ctx.PC_I18N[k]).sort().join(',');
  assert.strictEqual(keys('tc'), keys('es')); assert.strictEqual(keys('sc'), keys('es'));
});
test('欄位帶入、找不到的文字退回西語', () => {
  assert.strictEqual(C('pcT')('tc', 'hello', { name: 'Pedro' }), 'Pedro，你好');
  assert.strictEqual(C('pcT')('tc', 'notExistingKey'), 'notExistingKey');
});
test('簡體介面沒有大陸用語（登录、数据、信息、软件、网络、设置）', () => {
  const all = JSON.stringify(ctx.PC_I18N.sc);
  ['登录', '数据', '信息', '软件', '网络', '设置', '屏幕', '菜单'].forEach(w => assert.strictEqual(all.indexOf(w), -1, w));
});
test('簡體介面沒有留著繁體字', () => {
  const all = Object.values(ctx.PC_I18N.sc).join('');
  ['號', '電', '郵', '驗', '設', '時', '課', '費', '載', '連', '資', '發', '訊', '還', '這', '麼'].forEach(c => assert.strictEqual(all.indexOf(c), -1, c));
});
test('登入錯誤代碼對應', () => {
  assert.strictEqual(C('pcAuthErrorKey')('auth/invalid-credential'), 'errLogin');
  assert.strictEqual(C('pcAuthErrorKey')('auth/email-already-in-use'), 'errExists');
  assert.strictEqual(C('pcAuthErrorKey')('whatever'), 'errOther');
});


console.log('\n作業（學生版不含答案、自動批改）');
const SAMPLE = {
  meta: { title: '把字句', grammar: '把字句' },
  opts: { cueEs: true },
  sections: [
    { id: 's1', type: 'fill', enabled: true, bank: ['放', '拿'], items: [
      { id: 'f1', enabled: true, zh: '請你__書放在桌上。', answer: '把', es: 'Pon el libro en la mesa.', note: '老師備註' },
      { id: 'f2', enabled: false, zh: '被停用的題__', answer: '把', es: '' }] },
    { id: 's2', type: 'cloze', enabled: true, bank: ['把', '被'], items: [{ id: 'c1', enabled: true, text: '我{1}書放好，書{2}我放在桌上。', answers: ['把', '被'], es: 'x' }] },
    { id: 's3', type: 'order', enabled: true, bank: [], items: [{ id: 'o1', enabled: true, tokens: ['放', '我', '把', '書', '好'], answer: '我把書放好', es: 'Puse el libro.' }] },
    { id: 's4', type: 'choice', enabled: true, bank: [], items: [{ id: 'ch1', enabled: true, es: 'Elige', options: ['我書把放好', '我把書放好', '把我書放好'], answer: 1 }] },
    { id: 's5', type: 'fix', enabled: true, bank: [], items: [{ id: 'x1', enabled: true, wrong: '我書把放好', correct: '我把書放好', tip: '提示' }] },
    { id: 's6', type: 'translate', enabled: true, bank: [], items: [{ id: 't1', enabled: true, es: 'Pon el libro.', vocab: '放', answer: '請把書擺到桌上' }] },
    { id: 's7', type: 'zh2es', enabled: true, bank: [], items: [{ id: 'z1', enabled: true, zh: '我把書放好', vocab: '', answer: 'Dejé el libro bien puesto' }] },
    { id: 's8', type: 'match', enabled: true, bank: [], items: [
      { id: 'm1', enabled: true, zh: '放', es: 'poner' }, { id: 'm2', enabled: true, zh: '拿', es: 'tomar' }, { id: 'm3', enabled: true, zh: '看', es: 'mirar' }, { id: 'm4', enabled: true, zh: '吃', es: 'comer' }] },
    { id: 's9', type: 'sentence', enabled: true, bank: [], items: [{ id: 'se1', enabled: true, cue: '把', es: '', answer: '我把書放好。' }] }
  ]
};
test('總分：段落填空每個空 1 分，其他每題 1 分，停用的題目不算', () => {
  assert.strictEqual(C('hwTotal')(SAMPLE), 1 + 2 + 1 + 1 + 1 + 1 + 1 + 4 + 1);
});
test('學生版：沒有任何答案欄位，也沒有標準答案的文字', () => {
  const v = C('hwBuildStudent')(SAMPLE), txt = JSON.stringify(v);
  ['"answer"', '"answers"', '"correct"', '"tip"', '"note"', '老師備註', '提示', '請把書擺到桌上', 'Dejé el libro'].forEach(k => assert.ok(!txt.includes(k), '不該出現：' + k));
  assert.strictEqual(v.total, 13);
  assert.strictEqual(v.sections.length, 9);
  assert.strictEqual(v.sections[0].items.length, 1);      // 停用的題目不給學生
});
test('學生版：選擇題保留原始選項編號，配對題右欄只有西文且已打散', () => {
  const v = C('hwBuildStudent')(SAMPLE);
  assert.strictEqual(J(v.sections[3].items[0].options.map(o => o.i)), J([0, 1, 2]));
  const m = v.sections[7];
  assert.strictEqual(J(m.items.map(i => i.zh)), J(['放', '拿', '看', '吃']));
  assert.strictEqual(J(m.rights.slice().sort()), J(['comer', 'mirar', 'poner', 'tomar']));
  assert.notStrictEqual(J(m.rights), J(['poner', 'tomar', 'mirar', 'comer']));
});
test('配對題打散順序是固定的（同一份練習單每次都一樣）', () => {
  const a = C('hwMatchPerm')(SAMPLE.sections[7].items), b = C('hwMatchPerm')(SAMPLE.sections[7].items);
  assert.strictEqual(J(a), J(b)); assert.strictEqual(J(a.slice().sort()), J([0, 1, 2, 3]));
});
test('全對：自動批改的題目都拿滿分，西翻中／中翻西／造句留給老師', () => {
  const perm = C('hwMatchPerm')(SAMPLE.sections[7].items);
  const ans = { f1: '把', c1: ['把', '被'], o1: ['我', '把', '書', '放', '好'], ch1: 1, x1: '我把書放好。', t1: '請把書擺到桌上', z1: 'x', se1: 'y' };
  const rights = k => perm.indexOf(k);
  ans.m1 = rights(0); ans.m2 = rights(1); ans.m3 = rights(2); ans.m4 = rights(3);
  const g = C('hwAutoGrade')(SAMPLE, ans);
  assert.strictEqual(g.max, 13); assert.strictEqual(g.autoMax, 10); assert.strictEqual(g.autoGot, 10); assert.strictEqual(g.manual, 3);
  assert.strictEqual(g.items.t1.got, null); assert.strictEqual(g.items.t1.auto, false);
});
test('全錯或沒作答：自動題 0 分，不會當掉', () => {
  const g = C('hwAutoGrade')(SAMPLE, { f1: '被', c1: ['被', '把'], o1: ['書', '我'], ch1: 0, x1: '', m1: 99 });
  assert.strictEqual(g.autoGot, 0); assert.strictEqual(g.items.c1.blanks.join(), 'false,false');
  assert.strictEqual(C('hwAutoGrade')(SAMPLE, null).autoGot, 0);
});
test('段落填空答對一半拿一半分數；空白不算對', () => {
  const g = C('hwAutoGrade')(SAMPLE, { c1: ['把', ''] });
  assert.strictEqual(g.items.c1.got, 1); assert.strictEqual(g.items.c1.ok, false);
});
test('比對時忽略標點、空白、大小寫', () => {
  const g = C('hwAutoGrade')(SAMPLE, { f1: ' 把 ', x1: '我 把 書 放 好！' });
  assert.strictEqual(g.items.f1.got, 1); assert.strictEqual(g.items.x1.got, 1);
});
test('發給學生的文件：狀態是 todo、答案是空的、不含標準答案', () => {
  const d = C('hwAssignDoc')('w1', SAMPLE, 123);
  assert.strictEqual(d.status, 'todo'); assert.strictEqual(J(d.answers), '{}'); assert.strictEqual(d.wid, 'w1'); assert.strictEqual(d.total, 13);
  assert.ok(!JSON.stringify(d).includes('"answer"'));
});
test('資料夾裡的 portal-hw.js 用到的 Firestore 文件格式，不含 undefined（Firestore 不接受）', () => {
  const d = C('hwAssignDoc')('w1', SAMPLE, 123);
  assert.ok(!/undefined/.test(JSON.stringify(d, (k, v) => v === undefined ? 'undefined' : v)));
});
test('標準答案文字：選擇題顯示字母加選項、段落填空用頓號、配對顯示西文', () => {
  const K = C('hwKeyText');
  assert.strictEqual(K('choice', { options: ['甲', '乙'], answer: 1 }), 'B　乙');
  assert.strictEqual(K('cloze', { answers: ['把', '被'] }), '把、被');
  assert.strictEqual(K('match', { es: 'poner' }), 'poner');
  assert.strictEqual(K('fix', { correct: '我把書放好' }), '我把書放好');
});
test('批改總分：半分加總、四捨五入到 0.5', () => {
  const r = C('hwSumReview')({ a: { got: 1, max: 1 }, b: { got: 0.5, max: 1 }, c: { got: 0, max: 2 } });
  assert.strictEqual(r.got, 1.5); assert.strictEqual(r.max, 4);
});
test('Word 批改用的標準答案清單：一題一行、含大題編號', () => {
  const L = C('hwKeyLines')(SAMPLE);
  assert.ok(L.length > 0 && L.every(x => typeof x.key === 'string' && typeof x.no === 'number'));
});

console.log('\n作業：簡體作答也算對');
test('學生用簡體字作答，能對上繁體的標準答案（填空、段落填空、排序、改錯）', () => {
  const S2 = { meta: { title: 't' }, sections: [
    { id: 's1', type: 'fill', enabled: true, bank: [], items: [{ id: 'f1', enabled: true, zh: '我__書。', answer: '買' }] },
    { id: 's2', type: 'cloze', enabled: true, bank: [], items: [{ id: 'c1', enabled: true, text: '{1}喜歡{2}', answers: ['我', '學習'] }] },
    { id: 's3', type: 'order', enabled: true, items: [{ id: 'o1', enabled: true, tokens: ['我', '喜歡', '電腦'], answer: '我喜歡電腦' }] },
    { id: 's4', type: 'fix', enabled: true, items: [{ id: 'x1', enabled: true, wrong: '他很高興了', correct: '他很高興' }] }
  ] };
  const g = C('hwAutoGrade')(S2, { f1: '买', c1: ['我', '学习'], o1: ['我', '喜欢', '电脑'], x1: '他很高兴' });
  assert.strictEqual(g.autoGot, g.autoMax);
  const bad = C('hwAutoGrade')(S2, { f1: '卖', c1: ['你', '学习'], o1: ['我', '电脑', '喜欢'], x1: '他很高兴了' });
  assert.strictEqual(bad.autoGot, 1);   // 只有段落填空的「學習」那一格對
});
test('繁體作答照樣對', () => {
  const S2 = { sections: [{ id: 's1', type: 'fill', enabled: true, items: [{ id: 'f1', enabled: true, zh: '我__書。', answer: '買' }] }] };
  assert.strictEqual(C('hwAutoGrade')(S2, { f1: '買' }).autoGot, 1);
});

test('派出作業時，生詞表（中文＋西文）一起存進去，學生頁單字總表就有西文意思', () => {
  const S3 = { meta: { title: 't' }, vocab: [{ zh: '醫生', es: 'médico', esSrc: '醫生' }, { zh: '健康', es: '' }, { zh: '', es: 'x' }],
    sections: [{ id: 's1', type: 'fill', enabled: true, items: [{ id: 'f1', enabled: true, zh: '我__書。', answer: '買' }] }] };
  const d = C('hwAssignDoc')('w1', S3, 1);
  assert.strictEqual(J(d.vocab), J([{ zh: '醫生', es: 'médico', en: '' }, { zh: '健康', es: '', en: '' }]));
  const w = C('learnTotals')({ w1: d }, {}).words;
  assert.strictEqual(w.find(x => x.zh === '醫生').es, 'médico');
  assert.ok(!JSON.stringify(d).includes('"answer"'));
  assert.strictEqual(J(C('hwAssignDoc')('w2', { sections: [] }, 1).vocab), '[]');   // 沒有生詞表也不會壞
});

test('練習單的英文欄位：發給學生時一起存，沒有英文的舊練習單照舊', () => {
  const S4 = { meta: { title: 't', titleEn: 'T-en' }, vocab: [{ zh: '醫生', es: 'médico', en: 'doctor' }],
    sections: [
      { id: 's1', type: 'fill', enabled: true, items: [{ id: 'f1', enabled: true, zh: '我__書。', answer: '買', es: 'comprar', en: 'to buy' }] },
      { id: 's2', type: 'zh2es', enabled: true, items: [{ id: 'z1', enabled: true, zh: '你好', answer: 'hola', answerEn: 'hello', vocab: '你好 hola', vocabEn: '你好 hello' }] },
      { id: 's3', type: 'match', enabled: true, items: [{ id: 'm1', enabled: true, zh: '貓', es: 'gato', en: 'cat' }, { id: 'm2', enabled: true, zh: '狗', es: 'perro', en: 'dog' }] }] };
  const d = C('hwAssignDoc')('w9', S4, 1);
  assert.strictEqual(d.titleEn, 'T-en');
  assert.strictEqual(d.vocab[0].en, 'doctor');
  assert.strictEqual(d.sections[0].items[0].en, 'to buy');
  assert.strictEqual(d.sections[1].items[0].vocabEn, '你好 hello');
  assert.ok(!JSON.stringify(d).includes('"answerEn"'));
  assert.strictEqual(d.sections[2].rightsEn.length, 2);
  assert.strictEqual(C('hwKeyTextEn')('zh2es', S4.sections[1].items[0]), 'hello');
  const w = C('learnTotals')({ w9: d }, {}).words;
  assert.strictEqual(w.find(x => x.zh === '醫生').en, 'doctor');
  assert.strictEqual(w.find(x => x.zh === '你好').en, 'hello');
  const old = C('hwAssignDoc')('w8', { sections: [{ id: 's', type: 'fill', enabled: true, items: [{ id: 'a', enabled: true, zh: '__', answer: 'x', es: 'e' }] }] }, 1);
  assert.strictEqual(old.sections[0].items[0].en, undefined);
});

console.log('\n彈跳視窗（練習題、激勵句、提醒）');
const HWD = {
  w1: { status: 'todo', assignedAt: 1000, grammar: '比較句 ＋ 得字補語', sections: [
    { type: 'translate', items: [{ id: 'a', vocab: '媽媽 mamá · 做菜 cocinar · 好 bien' }, { id: 'b', vocab: '' }] },
    { type: 'zh2es', items: [{ id: 'c', vocab: '她 ella · 跑 correr' }] }, { type: 'fill', items: [{ id: 'd', zh: '___' }] }] },
  w2: { status: 'graded', assignedAt: 2000, grammar: '比較句', sections: [{ type: 'translate', items: [{ id: 'e', vocab: '媽媽 mamá' }] }] }
};
test('題庫：單字（中文＋西文）與語法點都抽得到，重複的只算一次', () => {
  const p = C('nudBuildPool')(HWD);
  assert.strictEqual(p.words.length, 5);
  assert.strictEqual(J(p.points), J(['比較句', '得字補語']));
  assert.ok(p.words.some(w => w.zh === '做菜' && w.es === 'cocinar'));
});
test('題庫：沒有練習單就是空的，出不了題', () => {
  const p = C('nudBuildPool')({});
  assert.strictEqual(C('nudMakeQuestion')(p, 'tc', () => 0.1), null);
});
test('題庫：之後練習單變多，題庫跟著變大', () => {
  const one = C('nudBuildPool')({ w2: HWD.w2 }), all = C('nudBuildPool')(HWD);
  assert.ok(all.words.length > one.words.length && all.points.length > one.points.length);
});
test('5 種題型都出得到，且文字裡沒有留下 { }', () => {
  const p = C('nudBuildPool')(HWD), seen = {};
  for (let i = 0; i < 400; i++) { const q = C('nudMakeQuestion')(p, 'tc', Math.random); seen[q.kind] = 1; assert.ok(!/[{}]/.test(q.text), q.text); }
  assert.strictEqual(Object.keys(seen).sort().join(), 'meaning,recall,sentGram,sentWord,zhOf');
});
test('題型文字：三種語言的樣子', () => {
  const p = { words: [{ zh: '媽媽', es: 'mamá' }], points: ['比較句'] };
  const q = (k, l) => { for (let i = 0; i < 200; i++) { const r = C('nudMakeQuestion')(p, l, Math.random); if (r.kind === k) return r.text; } };
  assert.strictEqual(q('zhOf', 'tc'), '「mamá」的中文怎麼說？');
  assert.strictEqual(q('meaning', 'tc'), '「媽媽」是什麼意思？');
  assert.strictEqual(q('sentWord', 'tc'), '用「媽媽」造一個句子吧！然後傳給 Ben！');
  assert.strictEqual(q('sentGram', 'sc'), '用「比較句」造一个句子吧！然后传给 Ben！');
  assert.strictEqual(q('recall', 'tc'), '你還記得「比較句」怎麼用嗎？');
  assert.strictEqual(q('zhOf', 'es'), '¿Cómo se dice «mamá» en chino?');
});
test('只有語法點、沒有單字時，只出語法點題', () => {
  const p = { words: [], points: ['被字句'] };
  for (let i = 0; i < 100; i++) assert.ok(/sentGram|recall/.test(C('nudMakeQuestion')(p, 'tc', Math.random).kind));
});
test('激勵句：預設各 20 句，三種語言一樣多，簡體用台灣用字', () => {
  ['es', 'tc', 'sc'].forEach(l => assert.strictEqual(C('nudEncList')(null, l).length, 20));
  const sc = C('nudEncList')(null, 'sc').join('');
  assert.ok(!/視頻|軟件|網絡|信息/.test(sc) && /台湾/.test(sc));
});
test('激勵句：缺資料的句子（堂數、多久）會跳過，有資料才出現', () => {
  const none = new Set(); for (let i = 0; i < 500; i++) { const e = C('nudMakeEnc')(null, 'tc', {}, Math.random); none.add(e.text); assert.ok(!/[{}]/.test(e.text)); }
  assert.strictEqual(none.size, 18);
  const all = new Set(); for (let i = 0; i < 1500; i++) all.add(C('nudMakeEnc')(null, 'tc', { n: 12, t: '3 個月' }, Math.random).text);
  assert.ok(all.has('你已經跟 Ben 上了 12 堂課了，好棒！') && all.has('你已經學習中文 3 個月 了，繼續保持！'));
});
test('學了多久：天、月、年', () => {
  const S = C('nudSpan');
  assert.strictEqual(S('2026-11-01', '2026-11-11', 'tc'), '10 天');
  assert.strictEqual(S('2026-08-11', '2026-11-11', 'tc'), '3 個月');
  assert.strictEqual(S('2024-05-01', '2026-11-11', 'tc'), '2 年 6 個月');
  assert.strictEqual(S('2024-11-11', '2026-11-11', 'es'), '2 años');
  assert.strictEqual(S('', '2026-11-11', 'tc'), '');
  assert.strictEqual(S('2026-11-12', '2026-11-11', 'tc'), '');
});
test('後台改過的激勵句會取代預設；簡體沒填就用繁體', () => {
  const cfg = { enc: { tc: ['加油！', '你很棒'], sc: ['加油！', ''], es: [] } };
  assert.strictEqual(J(C('nudEncList')(cfg, 'sc')), J(['加油！', '你很棒']));
  assert.strictEqual(J(C('nudEncList')(cfg, 'es')), J(['加油！', '你很棒']));
});
const NOW = Date.UTC(2026, 10, 11, 4, 0, 0);
test('提醒：作業發出滿 3 天還沒交才提醒；批改好還沒看過才提醒', () => {
  const R = C('nudReminders');
  const d3 = { w: { status: 'todo', assignedAt: NOW - 3 * 86400000 } }, d2 = { w: { status: 'todo', assignedAt: NOW - 2 * 86400000 } };
  assert.strictEqual(R(null, { lang: 'tc', hwDocs: d3, now: NOW })[0].text, '你有 1 份作業還沒交，記得寫完傳上來喔！');
  assert.strictEqual(R(null, { lang: 'tc', hwDocs: d2, now: NOW }).length, 0);
  const g = { w: { status: 'graded' } };
  assert.strictEqual(R(null, { lang: 'tc', hwDocs: g, now: NOW, seenGraded: {} })[0].key, 'graded');
  assert.strictEqual(R(null, { lang: 'tc', hwDocs: g, now: NOW, seenGraded: { w: 1 } }).length, 0);
});
test('提醒：今天或明天有課；更久以後不提醒', () => {
  const R = C('nudReminders');
  assert.strictEqual(R(null, { lang: 'tc', next: { dd: 1, localStart: '10:00' } })[0].text, '明天 10:00 有課，別忘了喔！');
  assert.strictEqual(R(null, { lang: 'es', next: { dd: 0, localStart: '20:00' } })[0].text, '¡Hoy a las 20:00 tienes clase, no lo olvides!');
  assert.strictEqual(R(null, { lang: 'tc', next: { dd: 2, localStart: '10:00' } }).length, 0);
});
test('提醒：包堂剩 2 堂以下提醒續購；單堂付費在課前一天提醒「上課前記得提前付費唷！」', () => {
  const R = C('nudReminders');
  assert.strictEqual(R(null, { lang: 'tc', pay: 'package', remaining: 2 })[0].text, '你的課堂只剩 2 堂了，記得提前續購喔！');
  assert.strictEqual(R(null, { lang: 'tc', pay: 'package', remaining: 3 }).length, 0);
  assert.strictEqual(R(null, { lang: 'tc', pay: 'single', next: { dd: 1, localStart: '10:00' } }).map(x => x.key).join(), 'classSoon,paySingle');
  assert.strictEqual(R(null, { lang: 'tc', pay: 'single', next: { dd: 1, localStart: '10:00' } }).pop().text, '上課前記得提前付費唷！');
});
test('提醒：這位學生的繳費提醒關掉時不出現（其他提醒照常）', () => {
  const R = C('nudReminders');
  assert.strictEqual(R(null, { lang: 'tc', pay: 'package', remaining: 1, payOn: false }).length, 0);
  assert.strictEqual(R(null, { lang: 'tc', pay: 'package', remaining: 1, payOn: false, next: { dd: 1, localStart: '9:00' } }).length, 1);
});
test('後台改過的提醒文字會取代預設', () => {
  const cfg = { rem: { graded: { tc: '批改好囉', sc: '', es: '' } } };
  assert.strictEqual(C('nudReminders')(cfg, { lang: 'tc', hwDocs: { w: { status: 'graded' } } })[0].text, '批改好囉');
  assert.strictEqual(C('nudReminders')(cfg, { lang: 'sc', hwDocs: { w: { status: 'graded' } } })[0].text, '批改好囉');
  assert.strictEqual(C('nudReminders')(cfg, { lang: 'es', hwDocs: { w: { status: 'graded' } } })[0].text, '¡Tu tarea ya fue corregida, ve a verla!');
});
test('進頁面：沒題庫也沒提醒時只會出激勵句；有的話三種都有機會', () => {
  const O = C('nudOnEnter'), kinds = new Set();
  for (let i = 0; i < 100; i++) assert.strictEqual(O({ pool: { words: [], points: [] }, reminders: [], lang: 'tc', vars: {} }, Math.random).kind, 'enc');
  for (let i = 0; i < 300; i++) kinds.add(O({ pool: { words: [{ zh: '好', es: 'bien' }], points: [] }, reminders: [{ kind: 'rem', text: 'x' }], lang: 'tc', vars: {} }, Math.random).kind);
  assert.ok(kinds.has('enc') && kinds.has('rem') && kinds.has('sentWord'));
});

console.log('\n學習分頁');
test('三種語言的文字 key 一樣齊全', () => {
  const I = C('LEARN_I18N'), keys = Object.keys(I.tc).sort();
  ['es', 'sc'].forEach(l => assert.strictEqual(J(Object.keys(I[l]).sort()), J(keys), l));
  ['es', 'tc', 'sc'].forEach(l => assert.strictEqual(J(Object.keys(I[l].types).sort()), J(Object.keys(I.tc.types).sort())));
  assert.strictEqual(C('learnT')('es', 'logCount', { n: 3 }), '3 clases registradas');
});
test('簡體文字沒有大陸用語、沒有繁體字殘留', () => {
  const sc = JSON.stringify(C('LEARN_I18N').sc);
  assert.ok(!/紀錄|單字|複習|語法|能力這/.test(sc));
  assert.ok(sc.indexOf('纪录') >= 0 && sc.indexOf('单字') >= 0);
});
test('上課紀錄分組：月份新到舊、月內新到舊，壞資料略過', () => {
  const g = C('learnLogGroups')([{ d: '2026-10-03', p: '把' }, { d: '2026-11-02', p: '可以' }, { d: '2026-10-20', p: '比較句' }, { d: 'bad', p: 'x' }, { d: '2026-10-21', p: '  ' }, null]);
  assert.strictEqual(J(g.map(x => [x.ym, x.rows.map(r => r.p)])), J([['2026-11', ['可以']], ['2026-10', ['比較句', '把']]]));
  assert.strictEqual(C('learnLogGroups')(undefined).length, 0);
});
test('複習：只還不熟的、同一種子順序固定、不同種子會變', () => {
  const words = [{ zh: '一' }, { zh: '二' }, { zh: '三' }, { zh: '四' }, { zh: '五' }, { zh: '六' }, { zh: '' }, null];
  const D = C('learnDeck');
  assert.strictEqual(D(words, {}, false, 1).length, 6);
  assert.strictEqual(J(D(words, {}, false, 1)), J(D(words, {}, false, 1)));
  assert.notStrictEqual(J(D(words, {}, false, 1)), J(D(words, {}, false, 2)));
  assert.strictEqual(J(D(words, { '三': 1, '五': 1 }, true, 1).map(w => w.zh).sort()), J(['三', '五']));
  assert.strictEqual(D(words, {}, true, 1).length, 0);
});
test('能力：各題型答對率、走向；不顯示分數的作業不算；沒批改的不算', () => {
  const mk = (title, status, got, max, hide, ts) => ({ title, status, assignedAt: ts, result: status === 'graded' ? { got, max } : undefined,
    sections: [{ type: 'fill', items: [{ id: 'a' }, { id: 'b' }] }, { type: 'order', items: [{ id: 'c' }] }],
    review: status === 'graded' ? { hideScore: hide, gradedAt: ts, items: { a: { got: 1, max: 1 }, b: { got: 0, max: 1 }, c: { got: 1, max: 1 } } } : undefined });
  const r = C('learnAbility')({ x: mk('A', 'graded', 2, 3, false, 100), y: mk('B', 'graded', 3, 3, false, 200), z: mk('C', 'graded', 1, 3, true, 300), w: mk('D', 'submitted', 0, 0, false, 400) });
  assert.strictEqual(r.graded, 3);
  assert.strictEqual(J(r.byType), J({ fill: { got: 2, max: 4, pct: 50 }, order: { got: 2, max: 2, pct: 100 } }));
  assert.strictEqual(J(r.trend.map(t => [t.title, t.pct])), J([['A', 67], ['B', 100]]));
  assert.strictEqual(C('learnAbility')({}).graded, 0);
});
test('公布欄：輸入整理（空白、換行、長度上限）', () => {
  const B = C('boardClean');
  assert.strictEqual(B('  hola  \r\n\r\n\r\n\r\nmundo \n'), 'hola\n\nmundo');
  assert.strictEqual(B('   \n '), ''); assert.strictEqual(B(null), '');
  assert.strictEqual(B('a'.repeat(500)).length, 500); assert.strictEqual(B('a'.repeat(501)), null);
  assert.strictEqual(B('你'.repeat(500)).length, 500);
});
test('公布欄：排序（新的在前）、壞資料略過；私訊只收這位學生、舊的在前', () => {
  const S = C('boardSortDesc');
  assert.strictEqual(J(S([{ id: 'a', text: 'x', ts: 1 }, { id: 'b', text: 'y', ts: 3 }, { id: 'c', text: '', ts: 9 }, null, { id: 'd', text: 'z', ts: 3 }]).map(x => x.id)), J(['b', 'd', 'a']));
  const m = [{ id: '1', sid: 's1', from: 's', text: 'hi', ts: 5 }, { id: '2', sid: 's2', from: 's', text: 'no', ts: 6 }, { id: '3', sid: 's1', from: 't', text: 'yo', ts: 7 }, { id: '4', sid: 's1', from: 'x', text: 'bad', ts: 8 }];
  assert.strictEqual(J(C('dmThread')(m, 's1').map(x => x.id)), J(['1', '3']));
  assert.strictEqual(C('boardMaxTs')(m, x => x.from === 't'), 7); assert.strictEqual(C('boardMaxTs')([], null), 0);
});
test('私訊未讀：老師每位學生各自算（只算學生寫的、比老師看到的時間新的）', () => {
  const m = [{ sid: 's1', from: 's', ts: 10 }, { sid: 's1', from: 's', ts: 20 }, { sid: 's1', from: 't', ts: 30 }, { sid: 's2', from: 's', ts: 5 }];
  assert.strictEqual(J(C('dmUnreadBySid')(m, { s1: 10 })), J({ s1: 1, s2: 1 }));
  assert.strictEqual(J(C('dmUnreadBySid')(m, { s1: 20, s2: 5 })), '{}');
  assert.strictEqual(J(C('dmUnreadBySid')(null, null)), '{}');
});
test('紅點：第一次不亮（記下現在的）；之後特徵變了才亮；資料沒載入不判斷', () => {
  const N = C('newDots');
  let r = N({}, { log: '3|a', files: null });
  assert.strictEqual(J(r), J({ dot: { log: false, files: false }, seed: { log: '3|a' } }));
  r = N({ log: '3|a' }, { log: '3|a', files: '1|5' });
  assert.strictEqual(J(r.dot), J({ log: false, files: false })); assert.strictEqual(J(r.seed), J({ files: '1|5' }));
  r = N({ log: '3|a', files: '1|5' }, { log: '4|b', files: '1|5' });
  assert.strictEqual(J(r.dot), J({ log: true, files: false }));
});
test('紅點數字：公布欄數新的幾則；學習數量比上次多幾個；算不出來就沒有', () => {
  const K = C('newCounts');
  const lists = { board: [{ ts: 5 }, { ts: 9 }, { ts: 12 }], wall: [], dm: [{ ts: 3 }] };
  let r = K({ board: '5', dm: '3', wall: '0' }, { board: '12', dm: '3', wall: '0' }, lists);
  assert.strictEqual(J(r), J({ board: 2 }));
  r = K({ log: '3|a|x', review: '2/1', ability: '1|7', files: '1|5' }, { log: '5|b|x', review: '4/2', ability: '3|9', files: '2|8' }, {});
  assert.strictEqual(J(r), J({ log: 2, review: 3, ability: 2, files: 1 }));
  r = K({ log: '5|a|x', files: '3|5' }, { log: '5|a|y', files: '2|9' }, {});
  assert.strictEqual(J(r), '{}');
  r = K({}, { log: '3|a', files: null }, {});
  assert.strictEqual(J(r), '{}');
});
test('學習分頁的紅點特徵：沒載入好的是 null；內容變了特徵就變', () => {
  const L = C('learnSigs'), tot = { words: [1, 2], points: [1] };
  const base = { studentDoc: { log: [{ d: '2026-11-10', p: '把' }], next: { n: '可以' } }, hwDocs: {}, hwLoaded: true, tot, listReady: true, files: [] };
  const a = L(base);
  assert.strictEqual(a.log, '1|2026-11-10|可以'); assert.strictEqual(a.review, '2/1'); assert.strictEqual(a.files, '0|0');
  assert.strictEqual(L(Object.assign({}, base, { files: null })).files, null);
  assert.strictEqual(L(Object.assign({}, base, { listReady: false })).review, null);
  assert.strictEqual(L(Object.assign({}, base, { hwLoaded: false })).ability, null);
  const b = L(Object.assign({}, base, { files: [{ t: 9 }], hwDocs: { w: { status: 'graded', review: { gradedAt: 7 } } } }));
  assert.strictEqual(b.files, '1|9'); assert.strictEqual(b.ability, '1|7');
});
test('公布欄文字：三種語言的項目一樣多、都有字', () => {
  const k = Object.keys(C('BOARD_I18N').tc).sort();
  ['es', 'sc'].forEach(l => assert.strictEqual(J(Object.keys(C('BOARD_I18N')[l]).sort()), J(k), l));
  k.forEach(x => ['es', 'tc', 'sc'].forEach(l => assert.ok(String(C('BOARD_I18N')[l][x]).length > 0, l + x)));
});
test('複習：新學的優先（同一批才打散）；西→中只出有西文意思的', () => {
  const D = C('learnDeck');
  const words = [{ zh: '舊1', t: 100, es: 'a' }, { zh: '舊2', t: 100, es: 'b' }, { zh: '新', t: 300, es: 'c' }, { zh: '中', t: 200 }];
  const d = D(words, {}, false, 1).map(w => w.zh);
  assert.strictEqual(d[0], '新'); assert.strictEqual(d[1], '中'); assert.strictEqual(J(d.slice(2).sort()), J(['舊1', '舊2']));
  assert.strictEqual(D(words, {}, false, 1, 'e2z').length, 3);
  assert.ok(!D(words, {}, false, 1, 'e2z').some(w => w.zh === '中'));
});
test('單字／語法總表：練習單自動匯入＋老師補充、改、隱藏；新的在前', () => {
  const hw = { a: { assignedAt: 100, grammar: '把＋可以', vocab: [{ zh: '做菜', es: 'cocinar' }] },
    b: { assignedAt: 200, sections: [{ items: [{ vocab: '放 poner · 桌子 mesa' }] }] } };
  const r = C('learnTotals')(hw, { words: [{ zh: '做菜', py: 'zuò cài' }, { zh: '電腦', py: 'diàn nǎo', es: 'computadora', t: 300 }, { zh: '放', py: 'fàng', es: 'colocar' }],
    hideW: ['桌子'], points: [{ n: '比較句', t: 50 }], hideP: ['可以'] });
  assert.strictEqual(J(r.words.map(w => w.zh)), J(['電腦', '放', '做菜']));
  const z = r.words.find(w => w.zh === '做菜'); assert.strictEqual(z.py, 'zuò cài'); assert.strictEqual(z.es, 'cocinar');   // 老師只補拼音，西文沿用練習單
  assert.strictEqual(r.words.find(w => w.zh === '放').es, 'colocar');                                                         // 老師改過的意思優先
  assert.strictEqual(J(r.points.map(p => p.n)), J(['把', '比較句']));
  assert.strictEqual(C('learnTotals')(null, null).words.length, 0);
  // 壞資料不會讓它出錯
  assert.strictEqual(C('learnTotals')({ x: null }, { words: [null, { zh: '' }, { zh: ' 好 ' }], points: [null, {}] }).words.length, 1);
});
test('「還不熟」標記：雲端格式（字串陣列）來回轉換、壞資料略過', () => {
  const d = C('learnMarksToDoc')({ '做菜': 1, '放': 1, '好': 0 }, 123);
  assert.strictEqual(J(d), J({ v: 1, nf: ['做菜', '放'], updatedAt: 123 }));
  assert.strictEqual(J(C('learnMarksFromDoc')({ nf: ['做菜', 5, '', null, '放'] })), J({ '做菜': 1, '放': 1 }));
  assert.strictEqual(J(C('learnMarksFromDoc')(null)), '{}');
});
test('教材：只收 Google Drive／Docs 的 https 連結，新的在上面', () => {
  const f = C('learnFiles')({ files: [{ n: 'a.pdf', u: 'https://drive.google.com/file/d/1/view', t: 1 }, { n: '', u: 'https://docs.google.com/x', t: 5 },
    { n: 'bad', u: 'http://drive.google.com/x', t: 9 }, { n: 'evil', u: 'javascript:alert(1)', t: 9 }, { n: 'o', u: 'https://evil.com/drive.google.com/', t: 9 }, null] });
  assert.strictEqual(J(f.map(x => [x.n, x.t])), J([['教材', 5], ['a.pdf', 1]]));
  assert.strictEqual(C('learnFiles')(null).length, 0);
});

console.log('\n單字量對照');
test('覆蓋率、連續達標 75%、單字太少不評估', () => {
  const data = { t: { 我: 1, 你: 1, 他: 1, 好: 1, 學: 2, 校: 2 }, h: { 我: 1 }, ts: [4, 2, 5, 5, 5, 5], hs: [1, 1, 1, 1, 1, 1, 1] };
  const ws = ['我', '你', '他', '學', '校', '沒有'].map(zh => ({ zh }));
  const few = C('learnLevels')(ws, data);
  assert.strictEqual(few.tocfl.enough, false);
  assert.strictEqual(few.tocfl.reached, 0);
  const many = C('learnLevels')(ws, data, 0.75, 3);
  assert.strictEqual(many.tocfl.matched, 5);
  assert.strictEqual(many.tocfl.levels[0].pct, 75);
  assert.strictEqual(many.tocfl.reached, 2);
  assert.strictEqual(many.tocfl.learning, 3);
  assert.strictEqual(many.cefr.levels[1].lv, 'A1');   // 第 2 級（入門）才是 A1
  assert.strictEqual(C('learnLevels')(ws, null).tocfl, null);
});
test('老師設起點 B1：B1 以下算已會，單字少也能評估', () => {
  const data = { t: { 我: 1 }, h: { 我: 1 }, ts: [4, 2, 5, 5, 5, 5], hs: [1, 1, 1, 1, 1, 1, 1] };
  const r = C('learnLevels')([{ zh: '我' }], data, 0.75, 30, { cefr: 'B1' });
  assert.strictEqual(r.tocfl.enough, true);
  assert.strictEqual(r.tocfl.reached, 4);   // 八千詞第 4 級（進階）＝B1
  assert.strictEqual(r.cefr.levels[r.cefr.reached - 1].lv, 'B1');
  assert.strictEqual(r.tocfl.learning, 5);
  assert.strictEqual(r.tocfl.levels[3].pct, 100);
  assert.strictEqual(r.tocfl.levels[4].pct, 0);
  assert.strictEqual(C('learnLevels')([{ zh: '我' }], data, 0.75, 30, { cefr: 'C2' }).tocfl.reached, 6);
  assert.strictEqual(r.hsk.reached, 3);
  assert.strictEqual(r.start, 'B1');
  assert.strictEqual(C('learnLevels')([{ zh: '我' }], data, 0.75, 30, { cefr: '' }).tocfl.enough, false);
});
test('語法點對照：標題一樣自動分冊，對不上的列出來，手動分過就記住', () => {
  const map = { books: { 1: 'A1–A2', 2: 'A2–B1', 3: 'B1' }, titles: { 把字句: 1, 比較句: 2, 得字補語: 3, 嗎: 1 } };
  const pts = ['把字句', '「比較句」', '怪文法', '得字補語'].map(n => ({ n }));
  const g = C('learnGrammar')(pts, map, {});
  assert.strictEqual(g.matched, 3);
  assert.strictEqual(g.unmatched.join(), '怪文法');
  assert.strictEqual(g.cefr, 'B1');   // 沒有任何一冊有 3 個，取最高的第 3 冊
  const g2 = C('learnGrammar')(pts, map, { 怪文法: 1 });
  assert.strictEqual(g2.unmatched.length, 0);
  assert.strictEqual(g2.matched, 4);
  assert.strictEqual(C('learnGrammar')(pts, map, { 怪文法: 0 }).unmatched.length, 0);
  assert.strictEqual(C('learnGrammar')(pts, null, {}).cefr, '');
});
test('真實對照表：載入後 我／你好 等基本字在第 1 級', () => {
  const c2 = vm.createContext({ window: {} });
  vm.runInContext(fs.readFileSync(path.join(root, 'levels-data.js'), 'utf8'), c2);
  const D = c2.window.LEVELS_DATA;
  assert.ok(D.t['你好'] === 1 || D.t['你'] === 1);
  assert.strictEqual(D.h['謝謝'], 1);
  assert.strictEqual(D.ts.length, 6);
  assert.strictEqual(D.hs.length, 7);
});

console.log('\n能力分級測驗');
{
  const c3 = vm.createContext({ window: {}, Math, Object, Array, String, JSON, document: {} });
  vm.runInContext(fs.readFileSync(path.join(root, 'placement-bank.js'), 'utf8'), c3);
  vm.runInContext(fs.readFileSync(path.join(root, 'placement.js'), 'utf8'), c3);
  const B = c3.window.PLACEMENT_BANK, P = n => c3[n];
  test('題庫：每個西文選項和閱讀題目都有英文，英文版選項不重複', () => {
    B.items.forEach(x => {
      if (x.q && x.q.e != null) assert.ok(x.q.n, x.id + ' q 缺英文');
      const ns = [];
      (x.o || []).forEach(o => { if (o.e != null) { assert.ok(o.n, x.id + ' 選項缺英文'); ns.push(o.n); } });
      assert.strictEqual(new Set(ns).size, ns.length, x.id + ' 英文選項重複');
    });
    assert.strictEqual(P('plMean')({ e: 'agua', n: 'water' }), 'agua');
  });
  test('題庫：每級 10 單字＋10 語法＋2 篇短文各 2 題，每題 4 個選項', () => {
    for (let lv = 1; lv <= 6; lv++) {
      assert.strictEqual(B.items.filter(x => x.lv === lv && x.k === 'v').length, 10);
      assert.strictEqual(B.items.filter(x => x.lv === lv && x.k === 'g').length, 10);
      assert.strictEqual(B.items.filter(x => x.lv === lv && x.k === 'r').length, 4);
    }
    assert.ok(B.items.filter(x => x.f !== 'o').every(x => x.o.length === 4));
    assert.strictEqual(new Set(B.items.map(x => x.id)).size, 144);
    assert.ok(B.items.filter(x => x.k !== 'r' && x.f !== 'o').every(x => x.o.every(o => o.e != null || (o.s && o.t && o.p)) ));
  });
  test('題庫：光看選項長短猜不到（正確答案最長的，每級單字不到 3 成、閱讀不到一半）', () => {
    ['e', 'n'].forEach(f => [1, 2, 3, 4, 5, 6].forEach(lv => [['v', 0.3], ['r', 0.5]].forEach(([k, max]) => {
      const a = B.items.filter(x => x.lv === lv && x.k === k && !x.f), hit = a.filter(x => x.o.slice(1).every(o => o[f].length < x.o[0][f].length)).length;
      assert.ok(hit / a.length <= max, [k, lv, f, hit].join(' '));
    })));
  });
  test('題庫：同一級的單字不會又拿去考語法，單字的級跟八千詞一樣', () => {
    const w3 = vm.createContext({ window: {} }); vm.runInContext(fs.readFileSync(path.join(root, 'levels-data.js'), 'utf8'), w3);
    const wd = x => x.f === 'w' ? x.o[0].t : x.q.t, vs = B.items.filter(x => x.k === 'v').map(wd);
    assert.strictEqual(new Set(vs).size, 60);
    B.items.filter(x => x.k === 'v').forEach(x => assert.strictEqual(w3.window.LEVELS_DATA.t[wd(x)], x.lv, wd(x)));
    B.items.filter(x => x.k === 'g' && !x.f && x.lv > 1).forEach(x => assert.ok(!vs.includes(x.o[0].t), x.id));
  });
  test('排句子：B1 以上每級 3 題，所有正確排法都用得完詞塊；同字詞塊互換也算對', () => {
    [4, 5, 6].forEach(lv => { assert.strictEqual(B.items.filter(x => x.lv === lv && x.f === 'o').length, 3); assert.strictEqual(B.items.filter(x => x.lv === lv && x.f === 'c').length, 3); });
    const srt = t => [...t].sort().join('');
    B.items.filter(x => x.f === 'o').forEach(x => {
      assert.ok(P('plOrderOk')(x, x.w.map((_, i) => i)), x.id);
      assert.ok(!P('plOrderOk')(x, x.w.map((_, i) => i).reverse()), x.id);
      x.a.forEach(a => assert.strictEqual(srt(a), srt(x.w.map(w => w.t).join('')), x.id));
    });
    const yue = B.items.find(x => x.f === 'o' && x.w.filter(w => w.t === '越').length === 2);
    assert.ok(P('plOrderOk')(yue, [0, 3, 2, 1, 4]));
  });
  test('完整版：B1 以上每級填空、選句子、排句子各一題', () => {
    const q = P('plBuildFull')(B).filter(x => x.lv === 5 && x.k === 'g').map(x => x.f || '-').sort().join('');
    assert.strictEqual(q, '-co');
  });
  test('每題對錯：字數在規則限制內；規則擋掉時改存沒有 ans 的', () => {
    const s = P('plAnsStr')(P('plBuildFull')(B).map(x => ({ id: x.id, ok: true })));
    assert.ok(s.length <= 900 && s.split(',').length === 48 && /^[vgr]\d\.\d+:[01]$/.test(s.split(',')[0]));
  });
  test('完整版 48 題、快速版 8＋12 題，第二階段不重複第一階段的題', () => {
    assert.strictEqual(P('plBuildFull')(B).length, 48);
    const s1 = P('plStage1')(B), s2 = P('plStage2')(B, 3, s1.map(x => x.id));
    assert.strictEqual(s1.length, 8);
    assert.strictEqual(s2.length, 12);
    assert.ok(s2.every(x => !s1.some(y => y.id === x.id)));
    assert.strictEqual(J(P('plStage2')(B, 1, []).map(x => x.lv).filter((v, i, a) => a.indexOf(v) === i)), J([1, 2, 3]));
    assert.strictEqual(J(P('plStage2')(B, 6, []).map(x => x.lv).filter((v, i, a) => a.indexOf(v) === i)), J([4, 5, 6]));
  });
  test('粗估：要連續低一級也答對才升級', () => {
    const E = P('plEstimate');
    assert.strictEqual(E([{ lv: 1, ok: true }, { lv: 2, ok: true }, { lv: 4, ok: true }]), 2);
    assert.strictEqual(E([{ lv: 1, ok: true }, { lv: 2, ok: true }, { lv: 3, ok: true }, { lv: 4, ok: true }]), 4);
    assert.strictEqual(E([{ lv: 1, ok: false }]), 1);
  });
  const mk = (lv, c, n) => Array.from({ length: n }, (_, i) => ({ lv, ok: i < c, id: 'x' + lv + '-' + i }));
  test('計分：七成以上才算過、結果給範圍、等級照八千詞（第 2 級＝A1／TOCFL 1）', () => {
    const S = P('plScore');
    const r = S([].concat(mk(1, 4, 4), mk(2, 4, 4), mk(3, 3, 4), mk(4, 1, 4), mk(5, 0, 4)));
    assert.strictEqual(J([r.reached, r.cefr, r.tocfl]), J([3, 'A2', '2']));
    const r2 = S([].concat(mk(1, 4, 4), mk(2, 3, 4), mk(3, 2, 4)));
    assert.strictEqual(J([r2.reached, r2.cefr, r2.tocfl]), J([2, 'A1–A2', '1–2']));
    assert.strictEqual(S([].concat(mk(1, 8, 8), mk(2, 5, 8))).reached, 1);   // 8 題對 5 題不算過
    assert.strictEqual(S([].concat(mk(1, 8, 8), mk(2, 6, 8))).reached, 2);
    assert.strictEqual(J([S(mk(1, 4, 4)).cefr, S(mk(1, 4, 4)).tocfl]), J(['Pre-A1', '—']));
    assert.strictEqual(J([S(mk(1, 0, 4)).cefr, S(mk(1, 0, 4)).reached]), J(['<A1', 0]));
    const top = S([].concat(...[1, 2, 3, 4, 5, 6].map(l => mk(l, 8, 8))));
    assert.strictEqual(J([top.cefr, top.tocfl]), J(['C1', '5']));
  });
  test('只考一兩題的低等級錯了，不會把人打到最低', () => {
    const S = P('plScore');
    [1, 2, 3].forEach(miss => {
      const a = [].concat(mk(1, miss === 1 ? 0 : 1, 1), mk(2, miss === 2 ? 0 : 1, 1), mk(3, miss === 3 ? 1 : 2, 2), mk(4, 6, 6), mk(5, 5, 5), mk(6, 5, 5));
      assert.strictEqual(S(a).cefr, 'C1');
    });
  });
  test('快速版補考：最低那級沒過往下考、全過往上考、邊界確定就停；不出重複題', () => {
    const X = P('plExtra');
    const dn = X(B, [].concat(mk(3, 1, 4), mk(4, 0, 4), mk(5, 0, 4)));
    assert.strictEqual(dn.length, 4); assert.ok(dn.every(x => x.lv === 2));
    assert.ok(X(B, [].concat(mk(1, 4, 4), mk(2, 4, 4), mk(3, 4, 4))).every(x => x.lv === 4));
    assert.strictEqual(X(B, [].concat(mk(2, 4, 4), mk(3, 1, 4), mk(4, 0, 4))).length, 0);
    assert.strictEqual(X(B, mk(1, 0, 4)).length, 0);
    assert.strictEqual(X(B, [].concat(mk(4, 4, 4), mk(5, 4, 4), mk(6, 4, 4))).length, 0);
  });
  test('快速版整場跑 3000 次：會結束、不重複、題數和字數都在規則限制內', () => {
    for (let i = 0; i < 3000; i++) {
      const T = i % 7, an = q => q.map(x => ({ lv: x.lv, id: x.id, ok: Math.random() < (x.lv <= T ? 0.9 : 0.25) }));
      let a = an(P('plStage1')(B)); a = a.concat(an(P('plStage2')(B, P('plEstimate')(a), a.map(x => x.id))));
      for (let m, k = 0; (m = P('plExtra')(B, a)).length; k++) { assert.ok(k < 6); a = a.concat(an(m)); }
      const r = P('plScore')(a);
      assert.strictEqual(new Set(a.map(x => x.id)).size, a.length);
      assert.ok(a.length <= 32 && r.cefr.length <= 6 && r.tocfl.length <= 5);
    }
  });
}

console.log('\n後台新增單字：中文 西文 ｜ 英文');
{
  const src = fs.readFileSync(path.join(root, 'admin.html'), 'utf8');
  const fn = src.slice(src.indexOf('function vocParse(txt){'), src.indexOf('// 給 AI 的提示詞'));
  const pr = src.match(/const VOC_PROMPT = `([\s\S]*?)`;/)[1];
  const vm2 = vm.createContext({ nudParseVocab: C('nudParseVocab') });
  vm.runInContext(fn + ';this.vocParse = vocParse;', vm2);
  test('「中文 西文 ｜ 英文」三欄都拆得出來', () => {
    assert.strictEqual(J(vm2.vocParse('冰 hielo ｜ ice')), J([{ zh: '冰', es: 'hielo', en: 'ice' }]));
    assert.strictEqual(J(vm2.vocParse('便利商店 tienda de conveniencia | convenience store')), J([{ zh: '便利商店', es: 'tienda de conveniencia', en: 'convenience store' }]));
    assert.strictEqual(J(vm2.vocParse('花時間 llevar tiempo, dedicar tiempo ｜ take time, spend time')), J([{ zh: '花時間', es: 'llevar tiempo, dedicar tiempo', en: 'take time, spend time' }]));
  });
  test('舊寫法照舊：只有中文、中文＋西文、頓號分開', () => {
    assert.strictEqual(J(vm2.vocParse('做菜\n電腦 computadora')), J([{ zh: '做菜', es: '' }, { zh: '電腦', es: 'computadora' }]));
    assert.strictEqual(J(vm2.vocParse('冰、房間')), J([{ zh: '冰', es: '' }, { zh: '房間', es: '' }]));
  });
  test('只有中文加英文（西文留空）也行；多個字一行不套英文', () => {
    assert.strictEqual(J(vm2.vocParse('冰 ｜ ice')), J([{ zh: '冰', es: '', en: 'ice' }]));
    assert.strictEqual(J(vm2.vocParse('冰、房間 ｜ ice')), J([{ zh: '冰', es: '' }, { zh: '房間', es: '' }]));
  });
  test('AI 提示詞：講清楚格式、有範例，而且範例本身能被解析', () => {
    assert.ok(pr.includes('中文 西班牙文 ｜ 英文') && pr.includes('只輸出結果'));
    const ex = pr.split('範例：')[1].split('以下是')[0];
    assert.strictEqual(vm2.vocParse(ex).length, 3);
    assert.ok(vm2.vocParse(ex).every(v => v.zh && v.es && v.en));
  });
}

console.log('\n作業的拼音／注音');
test('拼音轉注音：一聲不標、輕聲加點、ü／y／w／整體認讀音節', () => {
  const Z = C('symToZhuyin');
  assert.strictEqual(J(['zhōng', 'nǐ', 'ma', 'yuè', 'wǒ', 'shì', 'xué', 'ér'].map(Z)), J(['ㄓㄨㄥ', 'ㄋㄧˇ', '˙ㄇㄚ', 'ㄩㄝˋ', 'ㄨㄛˇ', 'ㄕˋ', 'ㄒㄩㄝˊ', 'ㄦˊ']));
});
test('發給學生的作業：練習單選了拼音／注音才帶 rb，沒選就沒有', () => {
  const st = o => ({ meta: { title: 'x' }, opts: o, sections: [{ id: 's1', type: 'fill', enabled: true, items: [{ id: 'a', enabled: true, zh: '我__學生', es: 'soy' }] }], vocab: [] });
  assert.strictEqual(C('hwAssignDoc')('w', st({ student: 'pinyin', cueEs: true }), 1).rb, 'pinyin');
  assert.strictEqual(C('hwAssignDoc')('w', st({ student: 'zhuyin' }), 1).rb, 'zhuyin');
  assert.strictEqual('rb' in C('hwAssignDoc')('w', st({ student: 'none' }), 1), false);
  assert.strictEqual('rb' in C('hwAssignDoc')('w', st({}), 1), false);
});

console.log('\n起始上課日期與上了多久');
test('四種語言都有「起始上課日期」「上了多久」文字', () => {
  ['tc', 'sc', 'es', 'en'].forEach(l => {
    assert.ok(C('pcT')(l, 'startedOn') !== 'startedOn', l + ' startedOn');
    assert.ok(C('pcT')(l, 'studyTime') !== 'studyTime', l + ' studyTime');
  });
});
test('上了多久：2026-02-13 到 2026-11-18 = 9 個月；不到一個月顯示天數', () => {
  assert.strictEqual(C('nudSpan')('2026-02-13', '2026-11-18', 'tc'), '9 個月');
  assert.strictEqual(C('nudSpan')('2026-11-01', '2026-11-18', 'tc'), '17 天');
  assert.strictEqual(C('nudSpan')('', '2026-11-18', 'tc'), '');
});

console.log('\n問卷調查');
test('基本模板：通過檢查、每題都有中西英、選項也有', () => {
  const t = C('svTemplate')();
  assert.strictEqual(C('svValidate')(t), '');
  assert.ok(t.questions.length >= 13);
  t.questions.forEach(q => {
    ['zh', 'es', 'en'].forEach(k => assert.ok(q[k], q.id + ' 缺 ' + k));
    (q.opts || []).forEach(o => ['zh', 'es', 'en'].forEach(k => assert.ok(o[k], q.id + '/' + o.id + ' 缺 ' + k)));
    assert.ok(q.t === 'text' || (q.opts && q.opts.length >= 2), q.id);
  });
  const ids = t.questions.map(q => q.id); assert.strictEqual(new Set(ids).size, ids.length);
});
test('發布：最後一題固定是「是否同意」，外語空白的欄位會去掉', () => {
  const sv = { title: 'x', questions: [{ id: 'q1', t: 'text', zh: '你好', es: ' ', en: 'Hi' }] };
  const qs = C('svPublishQs')(sv);
  assert.strictEqual(qs.length, 2); assert.strictEqual(qs[1].id, 'consent'); assert.strictEqual(qs[1].t, 'consent');
  assert.strictEqual('es' in qs[0], false); assert.strictEqual(qs[0].en, 'Hi');
  assert.strictEqual(sv.questions.length, 1);   // 沒動到原本的問卷
});
test('檢查：沒名字、沒題目、沒中文題目、選擇題少於 2 個選項都會擋', () => {
  const V = C('svValidate');
  assert.ok(V({ title: '', questions: [] }));
  assert.ok(V({ title: 'a', questions: [] }));
  assert.ok(V({ title: 'a', questions: [{ id: 'q1', t: 'text', zh: '' }] }));
  assert.ok(V({ title: 'a', questions: [{ id: 'q1', t: 'single', zh: 'x', opts: [{ id: 'o1', zh: 'a' }] }] }));
  assert.ok(V({ title: 'a', questions: [{ id: 'q1', t: 'single', zh: 'x', opts: [{ id: 'o1', zh: 'a' }, { id: 'o2', zh: '' }] }] }));
  assert.strictEqual(V({ title: 'a', questions: [{ id: 'q1', t: 'single', zh: 'x', opts: [{ id: 'o1', zh: 'a' }, { id: 'o2', zh: 'b' }] }] }), '');
});
test('新增空白題：選擇題預設有選項、量表預設五段', () => {
  assert.strictEqual(C('svBlankQ')('scale').opts.length, 5);
  assert.strictEqual(C('svBlankQ')('single').opts.length, 2);
  assert.strictEqual(C('svBlankQ')('text').opts, undefined);
  assert.strictEqual(C('svBlankQ')('???').t, 'text');
});
test('外語顯示：要的外語沒有就退到另一種', () => {
  const P = C('svPick');
  assert.strictEqual(J(P({ zh: '你', es: 'tú', en: 'you' }, 'en')), J({ zh: '你', fl: 'you' }));
  assert.strictEqual(J(P({ zh: '你', es: 'tú' }, 'en')), J({ zh: '你', fl: 'tú' }));
  assert.strictEqual(J(P({ zh: '你' }, 'es')), J({ zh: '你', fl: '' }));
});
test('答案整理：不存在的選項、別題的答案、超長文字都處理掉', () => {
  const qs = [{ id: 'a', t: 'text' }, { id: 'b', t: 'single', opts: [{ id: 'o1' }, { id: 'o2' }] }, { id: 'c', t: 'multi', opts: [{ id: 'o1' }, { id: 'o2' }] }];
  const out = C('svCleanAnswers')(qs, { a: '  hola \r\n', b: 'zzz', c: ['o1', 'o1', 'x', 'o2'], d: 'extra' });
  assert.strictEqual(J(out), J({ a: 'hola', c: ['o1', 'o2'] }));
  assert.strictEqual(C('svCleanAnswers')(qs, { a: 'x'.repeat(5000) }).a.length, 2000);
  assert.strictEqual(C('svUnansweredCount')(qs, { a: 'hi', b: 'o1' }), 1);
});
test('彙整：單選／複選人數、量表平均、開放題列出', () => {
  const qs = [{ id: 'a', t: 'text' }, { id: 'b', t: 'single', opts: [{ id: 'o1' }, { id: 'o2' }] }, { id: 'c', t: 'multi', opts: [{ id: 'o1' }, { id: 'o2' }] }, { id: 'd', t: 'scale', opts: [{ id: 'o1' }, { id: 'o2' }, { id: 'o3' }] }];
  const es = [{ answers: { a: 'x', b: 'o1', c: ['o1', 'o2'], d: 'o1' } }, { answers: { b: 'o1', c: ['o2'], d: 'o3' } }, { answers: { a: 'y', b: 'o2' } }];
  const r = C('svTally')(qs, es);
  assert.strictEqual(r.a.n, 2); assert.strictEqual(r.a.texts.length, 2);
  assert.strictEqual(J(r.b.counts), J({ o1: 2, o2: 1 }));
  assert.strictEqual(J(r.c.counts), J({ o1: 1, o2: 2 }));
  assert.strictEqual(r.d.avg, 2); assert.strictEqual(r.d.n, 2);
});
test('匯出：標題列＋每份回覆一列，選項用中文、複選用頓號', () => {
  const qs = [{ id: 'a', t: 'text', zh: '好嗎' }, { id: 'c', t: 'multi', zh: '功能', opts: [{ id: 'o1', zh: '作業' }, { id: 'o2', zh: '單字' }] }];
  const rows = C('svExportRows')(qs, [{ when: '2026/11/18', who: 'Pedro', answers: { a: 'bien', c: ['o1', 'o2'] } }]);
  assert.strictEqual(J(rows[0]), J(['填寫時間', '學生／名字', '1. 好嗎', '2. 功能']));
  assert.strictEqual(J(rows[1]), J(['2026/11/18', 'Pedro', 'bien', '作業、單字']));
});
test('問卷文字：四種語言的 key 一樣齊全', () => {
  const I = C('SV_I18N'); Object.keys(I.es).forEach(k => { ['en', 'tc', 'sc'].forEach(l => assert.ok(I[l][k], l + ' 缺 ' + k)); });
  assert.strictEqual(C('svT')('es', 'svRequiredMsg', { n: 3 }), 'Falta contestar: 3');
});

test('預設模板：13 題，對得上原本的滿意度調查（含「還有什麼想對老師說的嗎」，英文照原文；不含學生日誌的題目）', () => {
  const t = C('svTemplate')().questions;
  assert.strictEqual(t.length, 13);
  assert.ok(t.every(q => q.zh.indexOf('學生日誌') < 0), '預設模板不該有學生日誌的題目');
  assert.ok(t[12].zh.indexOf('還有什麼想對老師說的嗎') === 0 && t[12].es.indexOf('¿Hay algo más que te gustaría decirle al profesor?') === 0 && t[12].en.indexOf('Is there anything else you would like to tell the teacher?') === 0);
  assert.ok(t[0].en.indexOf('Is there anything in particular that you found especially helpful?') > -1);
  assert.ok(t[5].en.indexOf('clearly and in an easy-to-understand way') > -1);
});

test('WhatsApp 與學生日誌兩個模板：通過檢查、每題中西英、代號不重複、有自己的開頭、最多 60 題、題型對', () => {
  [['svTemplateWhatsapp', 'WhatsApp'], ['svTemplateDiary', '學生日誌']].forEach(([fn, word]) => {
    const t = C(fn)();
    assert.strictEqual(C('svValidate')(t), '', fn);
    assert.strictEqual(t.questions.length, 12, fn);
    assert.ok(t.title.indexOf(word) > -1, fn);
    ['zh', 'es', 'en'].forEach(k => assert.ok(t.intro[k].length > 40 && t.intro[k].length <= C('SV_INTRO_MAX'), fn + ' 開頭 ' + k));
    assert.notStrictEqual(t.intro.zh, C('svDefaultIntro')().zh, fn + ' 不該用一年學習的預設開頭');
    t.questions.forEach(q => {
      ['zh', 'es', 'en'].forEach(k => assert.ok(q[k], fn + '/' + q.id + ' 缺 ' + k));
      assert.ok(C('SV_TYPES').indexOf(q.t) > -1, q.id);
      (q.opts || []).forEach(o => ['zh', 'es', 'en'].forEach(k => assert.ok(o[k], fn + '/' + q.id + '/' + o.id + ' 缺 ' + k)));
      assert.ok(q.t === 'text' || (q.opts && q.opts.length >= 2), q.id);
    });
    const ids = t.questions.map(q => q.id); assert.strictEqual(new Set(ids).size, ids.length);
    const qs = C('svPublishQs')(t); assert.strictEqual(qs.length, 13); assert.strictEqual(qs[12].id, 'consent');
  });
  // 兩個模板互相獨立：改一份不會動到另一份
  const a = C('svTemplateWhatsapp')(); a.questions[0].zh = 'x'; assert.notStrictEqual(C('svTemplateWhatsapp')().questions[0].zh, 'x');
});

test('預設開頭：繁中、西文、英文都有，沒超過字數上限，在預設模板裡', () => {
  const d = C('svDefaultIntro')(), t = C('svTemplate')();
  ['zh', 'es', 'en'].forEach(k => { assert.ok(d[k].length > 40 && d[k].length <= C('SV_INTRO_MAX'), k); assert.strictEqual(t.intro[k], d[k]); });
  assert.ok(d.zh.indexOf('2026年') > -1 && d.zh.indexOf('繼續加油') > -1);
  assert.strictEqual(C('svValidate')(t), '');
});
test('開頭太長：擋下來；三種語言都空白：發布時沒有開頭；只有部分語言：只帶有的', () => {
  assert.ok(C('svValidate')({ title: 'a', intro: { zh: 'x'.repeat(1001) }, questions: [{ id: 'q', t: 'text', zh: 'a' }] }).indexOf('開頭太長') === 0);
  assert.strictEqual(C('svPublishIntro')({ intro: { zh: ' ', es: '', en: '' } }), null);
  assert.strictEqual(C('svPublishIntro')({}), null);
  assert.strictEqual(J(C('svPublishIntro')({ intro: { zh: ' 嗨\r\n你好 ', es: '', en: 'Hi' } })), J({ zh: '嗨\n你好', en: 'Hi' }));
});
test('公開版會帶開頭，沒有開頭就不帶這個欄位', () => {
  assert.strictEqual(J(C('svPublicDoc')({ title: 'T', qs: [], zh: 'tc', fl: 'es', createdAt: 1, intro: { zh: '嗨' } }).intro), J({ zh: '嗨' }));
  assert.ok(!('intro' in C('svPublicDoc')({ title: 'T', qs: [], zh: 'tc', fl: 'es', createdAt: 1 })));
});

console.log('\n問卷：公開連結、合併回覆、匯出、翻譯');
test('公開版只含題目和 open，不含老師資料；連結帶老師代號和發布代號', () => {
  const round = { surveyId: 'x', title: 'T', qs: [{ id: 'q1' }], zh: 'tc', fl: 'es', sids: ['s1'], pub: true, createdAt: 5 };
  const d = C('svPublicDoc')(round);
  assert.strictEqual(J(Object.keys(d).sort()), J(['createdAt', 'fl', 'open', 'qs', 'title', 'zh']));
  assert.strictEqual(d.open, true);
  assert.strictEqual(C('svPublicUrl')('https://x.io/a/', 'UID1', 'r 1'), 'https://x.io/a/survey.html?t=UID1&r=r%201');
});
test('名字：去空白、合併空白、最多 60 字', () => {
  assert.strictEqual(C('svCleanName')('  Ana   María '), 'Ana María');
  assert.strictEqual(C('svCleanName')(null), '');
  assert.strictEqual(C('svCleanName')('a'.repeat(100)).length, 60);
});
test('合併回覆：學生日誌交出的＋公開連結的；公開的可對應到學生；只算這次發布的', () => {
  const round = { sids: ['s1', 's2'] };
  const docs = { s1: { r1: { status: 'submitted', answers: { q1: 'a' }, submittedAt: 10, assignedAt: 1 } }, s2: { r1: { status: 'todo', answers: {}, assignedAt: 2 }, r2: { status: 'submitted', answers: {} } } };
  const resps = [{ id: 'x1', rid: 'r1', name: 'Luis', answers: { q1: 'b' }, ts: 30 }, { id: 'x2', rid: 'r1', name: 'Ana', answers: {}, ts: 20, sid: 's2' }, { id: 'x3', rid: 'r9', name: 'Otro', answers: {}, ts: 1 }];
  const nameOf = sid => ({ s1: '王一', s2: '李二' }[sid] || sid);
  const e = C('svCollect')('r1', round, docs, resps, nameOf);
  assert.strictEqual(e.length, 4);
  assert.strictEqual(e[0].who, '王一'); assert.strictEqual(e[0].status, 'submitted'); assert.strictEqual(e[0].ts, 10);
  assert.strictEqual(e[1].status, 'submitted'); assert.strictEqual(e[1].via, 'public'); assert.strictEqual(e[2].hidden, true);   // Ana 對應到李二（他自己那份沒填）：算李二已交，公開那筆不重複算
  assert.strictEqual(e[2].name, 'Ana'); assert.strictEqual(e[2].who, '李二（公開連結：Ana）'); assert.strictEqual(e[2].sid, 's2');   // 時間較早的先
  assert.strictEqual(e[3].who, 'Luis（公開連結）'); assert.strictEqual(e[3].kind, 'public'); assert.strictEqual(e[3].sid, '');
  assert.ok(e.every(x => x.key));
});
test('合併兩份發布：merged 裡的公開連結回覆也算進來；沒有 merged 的不受影響', () => {
  const resps = [{ id: 'x1', rid: 'r1', name: 'A', answers: {}, ts: 1 }, { id: 'x2', rid: 'r2', name: 'B', answers: {}, ts: 2 }, { id: 'x3', rid: 'r3', name: 'C', answers: {}, ts: 3 }];
  const docs = { s1: { r1: { status: 'submitted', answers: {}, submittedAt: 5 } } };
  const e = C('svCollect')('r1', { sids: ['s1'], merged: ['r2'] }, docs, resps, s => s);
  assert.strictEqual(JSON.stringify(e.map(x => x.who)), JSON.stringify(['s1', 'A（公開連結）', 'B（公開連結）']));   // r3 是別份，不算
  assert.strictEqual(C('svCollect')('r1', { sids: ['s1'] }, docs, resps, s => s).length, 2);
});
test('公開連結清單：自己的（pub）在前，併進來的在後，不重複', () => {
  const f = C('svLinkRids');
  assert.strictEqual(JSON.stringify(f('r1', { pub: true, merged: ['r2', 'r1', 'r3'] })), JSON.stringify(['r1', 'r2', 'r3']));
  assert.strictEqual(JSON.stringify(f('r1', { merged: ['r2'] })), JSON.stringify(['r2']));
  assert.strictEqual(JSON.stringify(f('r1', { sids: ['s1'] })), JSON.stringify([]));
  assert.strictEqual(JSON.stringify(f('r1', undefined)), JSON.stringify([]));
});
test('公開回覆對應到還沒填的學生：學生那筆算已交（via 公開連結），公開那筆標 hidden；學生已交就不動', () => {
  const docs = { s1: { r1: { status: 'todo', answers: {}, assignedAt: 1 } }, s2: { r1: { status: 'submitted', answers: { q1: 'a' }, submittedAt: 9, assignedAt: 1 } } };
  const resps = [{ id: 'x1', rid: 'r1', name: 'P', answers: { q1: 'b' }, ts: 30, sid: 's1' }, { id: 'x2', rid: 'r1', name: 'Q', answers: { q1: 'c' }, ts: 40, sid: 's2' }, { id: 'x3', rid: 'r1', name: 'R', answers: {}, ts: 50 }];
  const e = C('svCollect')('r1', { sids: ['s1', 's2'], pub: true }, docs, resps, s => s);
  const s1 = e.find(x => x.key === 's:s1'), x1 = e.find(x => x.id === 'x1'), x2 = e.find(x => x.id === 'x2'), x3 = e.find(x => x.id === 'x3');
  assert.strictEqual(s1.status, 'submitted'); assert.strictEqual(s1.via, 'public'); assert.strictEqual(s1.answers.q1, 'b'); assert.strictEqual(s1.ts, 30);
  assert.strictEqual(x1.hidden, true);
  assert.ok(!x2.hidden); assert.strictEqual(e.find(x => x.key === 's:s2').answers.q1, 'a');   // 學生已交：兩份都留，不蓋掉
  assert.ok(!x3.hidden);
  assert.strictEqual(e.length, 5);
});
test('合併回覆：沒有任何回覆也不會出錯', () => {
  assert.strictEqual(C('svCollect')('r1', undefined, {}, [], s => s).length, 0);
});
test('Excel：欄位字母 A、Z、AA；特殊符號和控制字元會處理；第一列粗體並凍結', () => {
  const c = C('svColName');
  assert.strictEqual(c(0), 'A'); assert.strictEqual(c(25), 'Z'); assert.strictEqual(c(26), 'AA'); assert.strictEqual(c(701), 'ZZ');
  const f = C('svXlsxFiles')([['時間', '名字'], ['a<b & "c"', 'x\u0001y\n換行']], '問卷/1:*?');
  ['[Content_Types].xml', '_rels/.rels', 'xl/workbook.xml', 'xl/_rels/workbook.xml.rels', 'xl/styles.xml', 'xl/worksheets/sheet1.xml'].forEach(k => assert.ok(f[k], '缺 ' + k));
  const sh = f['xl/worksheets/sheet1.xml'];
  assert.ok(sh.indexOf('a&lt;b &amp; &quot;c&quot;') > -1);
  assert.ok(sh.indexOf('\u0001') < 0);
  assert.ok(sh.indexOf('r="B2"') > -1 && sh.indexOf('s="1"') > -1 && sh.indexOf('state="frozen"') > -1);
  assert.ok(f['xl/workbook.xml'].indexOf('name="問卷 1   "') < 0 && /sheet name="[^\[\]*?\/\\:]+"/.test(f['xl/workbook.xml']));
});
test('Excel：工作表名稱最多 31 字，空的用「問卷」', () => {
  assert.strictEqual(C('svSheetName')('a'.repeat(50)).length, 31);
  assert.strictEqual(C('svSheetName')(''), '問卷');
});
test('翻譯：中文不用翻；Google 翻譯連結帶來源語言、目標繁體、文字有編碼', () => {
  const L = C('svLooksChinese');
  assert.strictEqual(L('我覺得很好'), true); assert.strictEqual(L('Muy bien'), false); assert.strictEqual(L('Muy bien 好'), false); assert.strictEqual(L(''), false);
  const u = C('svGoogleTranslateUrl')('Hola, ¿qué tal?', 'es');
  assert.ok(u.indexOf('sl=es') > -1 && u.indexOf('tl=zh-TW') > -1 && u.indexOf(encodeURIComponent('Hola, ¿qué tal?')) > -1);
  assert.ok(C('svGoogleTranslateUrl')('x'.repeat(5000)).length < 1700);
});

console.log('\n節慶主題（日期判斷與設定）');
test('聖誕節：12/22 到 12/27 才套用（前 3 天、後 2 天）', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2026-12-21', '2026-12-22', '2026-12-25', '2026-12-27', '2026-12-28'].map(pick)), J([null, 'xmas', 'xmas', 'xmas', null]));
});
test('跨年：1 月到 11 月沒有聖誕主題；每一年都一樣', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-01-01', '2026-06-15', '2026-11-30', '2027-12-23', '2028-12-26'].map(pick)), J([null, null, null, 'xmas', 'xmas']));
});
test('設定：自動／關閉／強制；強制到不存在的節慶就當沒有', () => {
  const res = C('ptResolve');
  assert.strictEqual(J([res(null, '2026-12-24'), res({ mode: 'auto' }, '2026-12-24'), res({ mode: 'off' }, '2026-12-24'), res({ mode: 'force', id: 'xmas' }, '2026-06-01'), res({ mode: 'force', id: 'nope' }, '2026-12-24'), res({ mode: 'auto' }, '2026-06-01')]),
    J(['xmas', 'xmas', null, 'xmas', null, null]));
});
test('範圍文字：給後台顯示 12/22–12/27', () => {
  assert.strictEqual(C('ptRangeText')('xmas', 2026), '12/22–12/27');
});
test('兩個節慶重疊：離節慶當天近的優先（用暫時加的假節慶驗證）', () => {
  vm.runInContext("PT_FEST.push({ id: 'fakeA', name: { tc: 'A' }, date: function(){ return [12, 28]; } })", ctx);
  try {
    const pick = C('ptPick');
    assert.strictEqual(J(['2026-12-24', '2026-12-25', '2026-12-26', '2026-12-28', '2026-12-30'].map(pick)), J(['xmas', 'xmas', 'xmas', 'fakeA', 'fakeA']));
  } finally { vm.runInContext("PT_FEST.pop()", ctx); }
  assert.strictEqual(C('ptPick')('2026-12-28'), null);
});
test('每個節慶都有四種語言名稱、問候語和配色', () => {
  vm.runInContext("PT_FEST.forEach(function(f){ ['es','en','tc','sc'].forEach(function(l){ if(!f.name[l] || !PT_GREET[f.id][l]) throw new Error(f.id + ' 缺 ' + l); }); if(!PT_ASSETS[f.id] || !PT_ASSETS[f.id].css) throw new Error(f.id + ' 沒有配色'); })", ctx);
});
test('日曆小記號：只有節慶當天有；沒套用主題時一律沒有', () => {
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'xmas' })", ctx);
  assert.ok(C('ptDayMark')('2026-12-25').indexOf('pt-star') > 0 && C('ptDayMark')('2026-12-24') === '');
  vm.runInContext("ptSetCfg({ mode: 'off' })", ctx);
  assert.strictEqual(C('ptDayMark')('2026-12-25'), '');
  assert.strictEqual(C('ptHelloDeco')('es'), '');
});
test('問候語：西文、英文、繁體、簡體各一套', () => {
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'xmas' })", ctx);
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Navidad!') > 0 && h('en').indexOf('Merry Christmas!') > 0 && h('tc').indexOf('聖誕快樂') > 0 && h('sc').indexOf('圣诞快乐') > 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});

test('萬聖節：10/28 到 10/31 套用（11/1 起由亡靈節接手），和聖誕節不會互相碰到', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2026-10-27', '2026-10-28', '2026-10-31', '2026-11-01', '2026-11-04', '2026-12-24', '2027-10-30'].map(pick)), J([null, 'halloween', 'halloween', 'muertos', null, 'xmas', 'halloween']));
  assert.strictEqual(C('ptRangeText')('halloween', 2026), '10/28–11/02');
});
test('萬聖節：設定可強制指定；日曆 10/31 有小南瓜、別天沒有；四語祝福', () => {
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'halloween' })", ctx);
  assert.ok(C('ptDayMark')('2026-10-31').indexOf('pt-star') > 0 && C('ptDayMark')('2026-10-30') === '' && C('ptDayMark')('2026-12-25') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Halloween!') > 0 && h('en').indexOf('Happy Halloween!') > 0 && h('tc').indexOf('萬聖節快樂') > 0 && h('sc').indexOf('万圣节快乐') > 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('春節：用日期表（2027 是 2/6）；套用範圍 2/3 到 2/8；前後一天都沒有', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-02-02', '2027-02-03', '2027-02-06', '2027-02-08', '2027-02-09'].map(pick)), J([null, 'cny', 'cny', 'cny', null]));
  assert.strictEqual(C('ptRangeText')('cny', 2027), '02/03–02/08');
});
test('春節：每年不同天（2026 2/17、2028 1/26），跨年不會誤套用', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2026-02-16', '2026-02-17', '2028-01-23', '2028-01-28', '2028-01-29', '2027-12-30', '2027-01-01'].map(pick)), J(['cny', 'cny', 'cny', 'cny', null, null, null]));
});
test('春節日期表：2027 與 2030 照官方曆（瀏覽器算會差一天），其他年份和瀏覽器的農曆一致；表外的年份用瀏覽器算', () => {
  const f = C('ptLunarNewYear');
  assert.strictEqual(J([f(2026), f(2027), f(2030), f(2040)]), J([[2, 17], [2, 6], [2, 3], [2, 12]]));
  const bad = vm.runInContext("(function(){var f=new Intl.DateTimeFormat('en-u-ca-chinese',{timeZone:'UTC',month:'numeric',day:'numeric'}),bad=[];for(var y=2025;y<=2040;y++){var want=PT_CNY[y],got=null;for(var i=0;i<60&&!got;i++){var t=new Date(Date.UTC(y,0,15+i,12)),m='',d='';f.formatToParts(t).forEach(function(x){if(x.type==='month')m=x.value;if(x.type==='day')d=x.value});if(m==='1'&&d==='1')got=[t.getUTCMonth()+1,t.getUTCDate()]}if(!got||got[0]!==want[0]||got[1]!==want[1])bad.push(y)}return bad})()", ctx);
  assert.strictEqual(J(Array.from(bad)), J([2027, 2030]));
  assert.strictEqual(J(Array.from(f(2041))), J([2, 1]));
});
test('春節：每個年份的日期都在 1/21 到 2/20 之間（日期表沒有打錯）', () => {
  const ok = vm.runInContext("Object.keys(PT_CNY).every(function(y){var m=PT_CNY[y][0],d=PT_CNY[y][1];return (m===1&&d>=21)||(m===2&&d<=20)})", ctx);
  assert.ok(ok);
});
test('春節：設定可強制指定；日曆 2/6 有小燈籠、別天沒有；四語祝福；不會和聖誕、萬聖節重疊', () => {
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'cny' })", ctx);
  assert.ok(C('ptDayMark')('2027-02-06').indexOf('pt-star') > 0 && C('ptDayMark')('2027-02-05') === '' && C('ptDayMark')('2026-12-25') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Año Nuevo Lunar!') > 0 && h('en').indexOf('Happy Lunar New Year!') > 0 && h('tc').indexOf('新年快樂') > 0 && h('sc').indexOf('恭喜发财') > 0 && h('sc').indexOf('恭喜發財') < 0);
  vm.runInContext("ptSetCfg(null)", ctx);
  const clash = vm.runInContext("(function(){var n=0;for(var y=2025;y<=2040;y++){var c=ptFestDay(ptFestById('cny'),y);['xmas','halloween'].forEach(function(id){for(var yy=y-1;yy<=y+1;yy++){var d=Math.abs(c-ptFestDay(ptFestById(id),yy));if(d<=PT_BEFORE+PT_AFTER)n++}})}return n})()", ctx);
  assert.strictEqual(clash, 0);
});
test('元宵：春節加 14 天（2027 是 2/20）；套用範圍 2/17 到 2/22；前後一天都沒有', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-02-16', '2027-02-17', '2027-02-20', '2027-02-22', '2027-02-23'].map(pick)), J([null, 'lantern', 'lantern', 'lantern', null]));
  assert.strictEqual(C('ptRangeText')('lantern', 2027), '02/17–02/22');
});
test('元宵：每年跟著春節走（2026 是 3/3、2028 是 2/9），跨月、閏年都對', () => {
  const day = y => vm.runInContext("ptFestById('lantern').date(" + y + ")", ctx);
  assert.strictEqual(J([day(2026), day(2027), day(2028), day(2030)].map(a => Array.from(a))), J([[3, 3], [2, 20], [2, 9], [2, 17]]));
  const pick = C('ptPick');
  assert.strictEqual(J(['2026-02-28', '2026-03-03', '2026-03-05', '2026-03-06', '2028-02-09'].map(pick)), J(['lantern', 'lantern', 'lantern', null, 'lantern']));
});
test('元宵：每一年（2025–2040）都剛好是春節後第 14 天，而且不會和春節、聖誕、萬聖節重疊', () => {
  const r = vm.runInContext("(function(){var bad=[];for(var y=2025;y<=2040;y++){var c=ptFestDay(ptFestById('cny'),y),l=ptFestDay(ptFestById('lantern'),y);if(l-c!==14)bad.push(y+'差'+(l-c));['cny','xmas','halloween'].forEach(function(id){for(var yy=y-1;yy<=y+1;yy++){if(id==='cny'&&yy===y)continue;if(Math.abs(l-ptFestDay(ptFestById(id),yy))<=PT_BEFORE+PT_AFTER)bad.push(y+'碰到'+id)}})}return bad})()", ctx);
  assert.strictEqual(J(Array.from(r)), J([]));
});
test('元宵：設定可強制指定；日曆 2/20 有小天燈、別天沒有；四語祝福（簡體用台灣用字）', () => {
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'lantern' })", ctx);
  assert.ok(C('ptDayMark')('2027-02-20').indexOf('pt-star') > 0 && C('ptDayMark')('2027-02-19') === '' && C('ptDayMark')('2027-02-06') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Fiesta de los Faroles!') > 0 && h('en').indexOf('Happy Lantern Festival!') > 0 && h('tc').indexOf('元宵節快樂') > 0 && h('sc').indexOf('元宵节快乐') > 0 && h('sc').indexOf('元宵節快樂') < 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('母親節：5 月第二個星期日（2026 5/10、2027 5/9、2028 5/14）；套用 5/6 到 5/11', () => {
  const day = y => Array.from(vm.runInContext("ptFestById('mother').date(" + y + ")", ctx));
  assert.strictEqual(J([day(2026), day(2027), day(2028), day(2029)]), J([[5, 10], [5, 9], [5, 14], [5, 13]]));
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-05-05', '2027-05-06', '2027-05-09', '2027-05-11', '2027-05-12'].map(pick)), J([null, 'mother', 'mother', 'mother', null]));
  assert.strictEqual(C('ptRangeText')('mother', 2027), '05/06–05/11');
});
test('母親節：2025–2040 每一年都剛好是星期日、日期在 5/8 到 5/14', () => {
  const bad = vm.runInContext("(function(){var b=[];for(var y=2025;y<=2040;y++){var d=ptFestById('mother').date(y);var w=new Date(Date.UTC(y,d[0]-1,d[1])).getUTCDay();if(d[0]!==5||d[1]<8||d[1]>14||w!==0)b.push(y)}return b})()", ctx);
  assert.strictEqual(J(Array.from(bad)), J([]));
});
test('父親節：8/8；套用 8/5 到 8/10；四語祝福；簡體用台灣用字', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-08-04', '2027-08-05', '2027-08-08', '2027-08-10', '2027-08-11'].map(pick)), J([null, 'father', 'father', 'father', null]));
  assert.strictEqual(C('ptRangeText')('father', 2027), '08/05–08/10');
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'father' })", ctx);
  assert.ok(C('ptDayMark')('2027-08-08').indexOf('pt-star') > 0 && C('ptDayMark')('2027-08-07') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Día del Padre!') > 0 && h('en').indexOf("Happy Father's Day!") > 0 && h('tc').indexOf('父親節快樂') > 0 && h('sc').indexOf('父亲节快乐') > 0 && h('sc').indexOf('父親節快樂') < 0);
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'mother' })", ctx);
  assert.ok(C('ptDayMark')('2027-05-09').indexOf('pt-star') > 0 && C('ptDayMark')('2027-05-08') === '');
  assert.ok(h('es').indexOf('¡Feliz Día de la Madre!') > 0 && h('en').indexOf("Happy Mother's Day!") > 0 && h('tc').indexOf('母親節快樂') > 0 && h('sc').indexOf('母亲节快乐') > 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('清明：4/4 或 4/5（2025–2040 對過天文計算）；套用前 3 天到後 2 天；四語祝福、簡體用台灣用字', () => {
  const want = {2025:4,2026:5,2027:5,2028:4,2029:4,2030:5,2031:5,2032:4,2033:4,2034:5,2035:5,2036:4,2037:4,2038:5,2039:5,2040:4};
  const bad = vm.runInContext("(function(w){var b=[];for(var y=2025;y<=2040;y++){var d=ptFestById('qingming').date(y);if(d[0]!==4||d[1]!==w[y])b.push(y)}return b})(" + J(want) + ")", ctx);
  assert.strictEqual(J(Array.from(bad)), J([]));
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-04-01', '2027-04-02', '2027-04-05', '2027-04-07', '2027-04-08'].map(pick)), J([null, 'qingming', 'qingming', 'qingming', null]));
  assert.strictEqual(C('ptRangeText')('qingming', 2027), '04/02–04/07');
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'qingming' })", ctx);
  assert.ok(C('ptDayMark')('2027-04-05').indexOf('pt-star') > 0 && C('ptDayMark')('2027-04-04') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Día de Qingming!') > 0 && h('en').indexOf('Happy Qingming Festival!') > 0 && h('tc').indexOf('清明節安康') > 0 && h('sc').indexOf('清明节安康') > 0 && h('sc').indexOf('清明節安康') < 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('端午：2025–2040 日期表（農曆五月初五，多個網站對過）；2027 是 6/9，套用 6/6 到 6/11；四語祝福', () => {
  const want = {2025:[5,31],2026:[6,19],2027:[6,9],2028:[5,28],2029:[6,16],2030:[6,5],2031:[6,24],2032:[6,12],2033:[6,1],2034:[6,20],2035:[6,10],2036:[5,30],2037:[6,18],2038:[6,7],2039:[5,27],2040:[6,14]};
  const bad = vm.runInContext("(function(w){var b=[];for(var y=2025;y<=2040;y++){var d=ptFestById('duanwu').date(y);if(d[0]!==w[y][0]||d[1]!==w[y][1])b.push(y)}return b})(" + J(want) + ")", ctx);
  assert.strictEqual(J(Array.from(bad)), J([]));
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-06-05', '2027-06-06', '2027-06-09', '2027-06-11', '2027-06-12'].map(pick)), J([null, 'duanwu', 'duanwu', 'duanwu', null]));
  assert.strictEqual(C('ptRangeText')('duanwu', 2027), '06/06–06/11');
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'duanwu' })", ctx);
  assert.ok(C('ptDayMark')('2027-06-09').indexOf('pt-star') > 0 && C('ptDayMark')('2027-06-08') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Festival del Bote del Dragón!') > 0 && h('en').indexOf('Happy Dragon Boat Festival!') > 0 && h('tc').indexOf('端午節快樂') > 0 && h('sc').indexOf('端午节快乐') > 0 && h('sc').indexOf('端午節快樂') < 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('中秋：2025–2040 日期表（農曆八月十五，多個網站對過）；2027 是 9/15，套用 9/12 到 9/17；四語祝福；是深色主題', () => {
  const want = {2025:[10,6],2026:[9,25],2027:[9,15],2028:[10,3],2029:[9,22],2030:[9,12],2031:[10,1],2032:[9,19],2033:[9,8],2034:[9,27],2035:[9,16],2036:[10,4],2037:[9,24],2038:[9,13],2039:[10,2],2040:[9,20]};
  const bad = vm.runInContext("(function(w){var b=[];for(var y=2025;y<=2040;y++){var d=ptFestById('midautumn').date(y);if(d[0]!==w[y][0]||d[1]!==w[y][1])b.push(y)}return b})(" + J(want) + ")", ctx);
  assert.strictEqual(J(Array.from(bad)), J([]));
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-09-11', '2027-09-12', '2027-09-15', '2027-09-17', '2027-09-18'].map(pick)), J([null, 'midautumn', 'midautumn', 'midautumn', null]));
  assert.strictEqual(C('ptRangeText')('midautumn', 2027), '09/12–09/17');
  assert.ok(vm.runInContext("PT_ASSETS.midautumn.css", ctx).indexOf('color-scheme:dark') > 0);
  vm.runInContext("ptSetCfg({ mode: 'force', id: 'midautumn' })", ctx);
  assert.ok(C('ptDayMark')('2027-09-15').indexOf('pt-star') > 0 && C('ptDayMark')('2027-09-14') === '');
  const h = l => C('ptHelloDeco')(l);
  assert.ok(h('es').indexOf('¡Feliz Festival de Medio Otoño!') > 0 && h('en').indexOf('Happy Mid-Autumn Festival!') > 0 && h('tc').indexOf('中秋節快樂') > 0 && h('sc').indexOf('中秋节快乐') > 0 && h('sc').indexOf('中秋節快樂') < 0);
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('清明、端午、中秋：備援函式（表外年份用）算得出 2027 的端午和中秋；各自都有自己的動畫', () => {
  assert.strictEqual(J(Array.from(vm.runInContext("ptLunarDate(2027, 5, 5, [3, 25])", ctx))), J([6, 9]));
  assert.strictEqual(J(Array.from(vm.runInContext("ptLunarDate(2027, 8, 15, [7, 25])", ctx))), J([9, 15]));
  ['qingming', 'duanwu', 'midautumn'].forEach(id => {
    const css = vm.runInContext("PT_ASSETS." + id + ".css", ctx);
    assert.ok(/@keyframes pt(rain|petal)/.test(css), id + ' 要自帶 @keyframes');
  });
});
test('國慶日（10/10）、教師節（9/28）、感恩節（11 月第四個星期四）、亡靈節（11/1）：日期、範圍、四語祝福', () => {
  const pick = C('ptPick');
  assert.strictEqual(J(['2027-10-06', '2027-10-07', '2027-10-10', '2027-10-12', '2027-10-13'].map(pick)), J([null, 'national', 'national', 'national', null]));
  assert.strictEqual(J(['2027-09-24', '2027-09-25', '2027-09-28', '2027-09-30', '2027-10-01'].map(pick)), J([null, 'teacher', 'teacher', 'teacher', null]));
  assert.strictEqual(J(['2027-11-21', '2027-11-22', '2027-11-25', '2027-11-27', '2027-11-28'].map(pick)), J([null, 'thanks', 'thanks', 'thanks', null]));
  assert.strictEqual(J(['2027-10-28', '2027-10-31', '2027-11-01', '2027-11-03', '2027-11-04'].map(pick)), J(['halloween', 'halloween', 'muertos', 'muertos', null]));
  const R = C('ptRangeText');
  assert.strictEqual(J([R('national', 2027), R('teacher', 2027), R('thanks', 2027), R('muertos', 2027)]), J(['10/07–10/12', '09/25–09/30', '11/22–11/27', '10/29–11/03']));
  const bad = vm.runInContext("(function(){var b=[];for(var y=2025;y<=2040;y++){var d=ptFestById('thanks').date(y),dow=new Date(Date.UTC(y,10,d[1])).getUTCDay();if(d[0]!==11||dow!==4||d[1]<22||d[1]>28)b.push(y)}return b})()", ctx);
  assert.strictEqual(J(Array.from(bad)), J([]));
  assert.strictEqual(J(Array.from(vm.runInContext("ptFestById('thanks').date(2026)", ctx))), J([11, 26]));
  const G = {
    national: [['es', '¡Feliz Día Nacional de Taiwán!'], ['en', 'Happy Taiwan National Day!'], ['tc', '國慶日快樂'], ['sc', '国庆日快乐']],
    teacher: [['es', '¡Feliz Día del Maestro!'], ['en', "Happy Teachers' Day!"], ['tc', '教師節快樂'], ['sc', '教师节快乐']],
    thanks: [['es', '¡Feliz Día de Acción de Gracias!'], ['en', 'Happy Thanksgiving!'], ['tc', '感恩節快樂'], ['sc', '感恩节快乐']],
    muertos: [['es', '¡Feliz Día de Muertos!'], ['en', 'Happy Day of the Dead!'], ['tc', '亡靈節快樂'], ['sc', '亡灵节快乐']]
  };
  const mark = { national: '2027-10-10', teacher: '2027-09-28', thanks: '2027-11-25', muertos: '2027-11-01' };
  Object.keys(G).forEach(id => {
    vm.runInContext("ptSetCfg({ mode: 'force', id: '" + id + "' })", ctx);
    G[id].forEach(([l, t]) => assert.ok(C('ptHelloDeco')(l).indexOf(t) > 0, id + ' ' + l));
    assert.ok(C('ptDayMark')(mark[id]).indexOf('pt-star') > 0 && C('ptDayMark')('2027-01-02') === '', id + ' 日曆記號');
    assert.ok(C('ptHelloDeco')('sc').indexOf(G[id][2][1]) < 0, id + ' 簡體不能出現繁體祝福');
    assert.ok(/@keyframes ptpetal/.test(vm.runInContext("PT_ASSETS." + id + ".css", ctx)), id + ' 要自帶動畫');
  });
  vm.runInContext("ptSetCfg(null)", ctx);
});
test('節慶範圍重疊：只允許（萬聖節/亡靈節、中秋/教師節、中秋/國慶日）；重疊的日子一律是離節慶當天近的優先', () => {
  const res = vm.runInContext("(function(){var okp={'halloween/muertos':1,'midautumn/teacher':1,'midautumn/national':1},bad=[],wrong=[];for(var y=2025;y<=2040;y++){var days=[];PT_FEST.forEach(function(f){days.push([f.id,ptFestDay(f,y)])});for(var i=0;i<days.length;i++)for(var j=i+1;j<days.length;j++){if(Math.abs(days[i][1]-days[j][1])<=PT_BEFORE+PT_AFTER){var a=days[i][0],b=days[j][0];if(!okp[a+'/'+b]&&!okp[b+'/'+a])bad.push(y+' '+a+'/'+b)}}for(var d=ptDayNum(y,1,1);d<=ptDayNum(y,12,31);d++){var cand=[];days.forEach(function(x){var df=d-x[1];if(df>=-PT_BEFORE&&df<=PT_AFTER)cand.push([Math.abs(df),x[0]])});if(cand.length>1){cand.sort(function(p,q){return p[0]-q[0]});var iso=ptIso(d),got=ptPick(iso),best=cand[0][0];if(cand.filter(function(c){return c[0]===best&&c[1]===got}).length!==1)wrong.push(iso+' '+got)}}}return {bad:bad,wrong:wrong}})()", ctx);
  assert.strictEqual(J(Array.from(res.bad)), J([]));
  assert.strictEqual(J(Array.from(res.wrong)), J([]));
});
test('每個節慶都有頁尾小場景、問候卡裝飾、日曆記號、動態效果種類', () => {
  vm.runInContext("PT_FEST.forEach(function(f){ var a = PT_ASSETS[f.id]; if (!a.foot() || !a.hello(['a','b']) || !a.mark() || !a.side().a || (a.fx !== 'snow' && a.fx !== 'bats' && a.fx !== 'petals' && a.fx !== 'lanterns')) throw new Error(f.id + ' 缺裝飾'); })", ctx);
});

console.log('\n學生群組');
test('沒有群組（一對一學生）：每個功能都開', () => {
  C('GRP_FEATURES').forEach(f => assert.strictEqual(C('grpOn')(null, '', f[0]), true));
});
test('群組讀不到設定時照預設：行事曆、上課紀錄、留言板、免費資源關；作業、私訊、問卷開', () => {
  const on = k => C('grpOn')(null, 'g_x', k);
  assert.deepStrictEqual(['lessons', 'log', 'wall', 'res'].map(on), [false, false, false, false]);
  assert.deepStrictEqual(['hw', 'dm', 'sv'].map(on), [true, true, true]);
});
test('老師改過的開關優先', () => {
  const cfg = { list: { g1: { name: 'A', on: { wall: true, hw: false } } } };
  assert.strictEqual(C('grpOn')(cfg, 'g1', 'wall'), true);
  assert.strictEqual(C('grpOn')(cfg, 'g1', 'hw'), false);
  assert.strictEqual(C('grpOn')(cfg, 'g1', 'dm'), true);
});

test('訂閱比對：舊的過期、新的有效 → 不停用；別組還有效 → 列出但不預先打勾', () => {
  const m = (e, x, g) => ({ email: e, expiresAt: x, groupId: g || 'v', name: e });
  const p = C('grpSubPlan')({ today: '2026-12-11', gid: 'g', subIds: ['v'],
    subMembers: [m('a@x.com', '2026-01-01'), m('a@x.com', '2027-01-01'), m('b@x.com', '2026-12-01'), m('b@x.com', '2027-01-01', 'other')],
    students: { grp_a: { group: 'g', name: 'A' }, grp_b: { group: 'g', name: 'B' } },
    roster: { grp_a: { email: 'a@x.com' }, grp_b: { email: 'b@x.com' } } });
  assert.strictEqual(JSON.stringify(p.stop.map(x => [x.sid, x.check])), '[["grp_b",false]]');
  assert.strictEqual(p.add.length, 0);
});

test('訂閱比對：一對一學生掛上訂閱；連好的只更新、絕不停用（含用不同信箱）', () => {
  const m = (e, x) => ({ email: e, expiresAt: x, groupId: 'v', name: e });
  const p = C('grpSubPlan')({ today: '2026-12-11', gid: 'g', subIds: ['v'],
    subMembers: [m('same@x.com', '2027-01-01'), m('pay@x.com', '2027-01-01'), m('gone@x.com', '2026-12-01')],
    students: { s1: { name: 'Same' }, s2: { name: 'Dos' }, s3: { name: 'Gone' } },
    roster: { s1: { email: 'same@x.com' }, s2: { email: 'dos@x.com', subGroup: 'g', subEmail: 'pay@x.com' }, s3: { email: 'gone@x.com', subGroup: 'g' } } });
  assert.strictEqual(J(p.attach.map(x => x.sid)), '["s1"]');
  assert.strictEqual(J(p.update.map(x => [x.sid, x.expires])), '[["s2","2027-01-01"],["s3","2026-12-01"]]');
  assert.strictEqual(p.add.length + p.stop.length + p.taken.length, 0);
});
test('連一對一：登入用一對一的信箱、訂閱用群組的；一對一沒信箱就沿用群組的；都沒有就不能連', () => {
  const f = C('grpLinkFields');
  let r = f({ email: 'Pay@x.com', subExpires: '2027-01-01' }, { email: 'a@x.com', script: 'tc' }, 'g');
  assert.strictEqual(J([r.email, r.subEmail, r.subGroup, r.subExpires, r.script]), '["a@x.com","pay@x.com","g","2027-01-01","tc"]');
  r = f({ email: 'b@x.com' }, undefined, 'g');
  assert.strictEqual(J([r.email, r.subEmail]), '["b@x.com","b@x.com"]');
  assert.strictEqual(f({}, {}, 'g'), null);
  assert.strictEqual(C('grpSubActive')({ subExpires: '2026-12-11' }, '2026-12-11'), false);
  assert.strictEqual(C('grpSubActive')({}, '2026-12-11'), true);
});

console.log('\n課後摘要');
test('lsumBuild：文法點、例句（照名稱對上）、單字；沒有 undefined', () => {
  const hd = { grammar: '把字句＋被字句', vocab: [{ zh: '書', es: 'libro', en: 'book' }, { zh: '桌子', es: 'mesa' }] };
  const st = { recap: [{ point: '把字句', examples: [{ zh: '我把書放好。', es: 'Puse el libro.', en: 'I put it.' }] }, { point: '補語', examples: [{ zh: '他跑得快。', es: 'Corre rápido.' }] }] };
  const d = C('lsumBuild')(hd, st, '2026-12-21', 1000, 'w1');
  assert.strictEqual(d.date, '2026-12-21'); assert.strictEqual(d.wid, 'w1');
  assert.strictEqual(JSON.stringify(d.points.map(p => [p.n, p.ex.length])), '[["把字句",1],["被字句",0],["補語",1]]');
  assert.strictEqual(d.vocab.length, 2);
  assert.ok(JSON.stringify(d).indexOf('undefined') < 0);
});
test('lsumBuild：沒有任何內容回 null；壞日期變空字串；超量被截斷', () => {
  assert.strictEqual(C('lsumBuild')({ grammar: '', vocab: [] }, {}, '2026-12-21', 1, 'w'), null);
  assert.strictEqual(C('lsumBuild')({ grammar: 'A', vocab: [] }, {}, 'abc', 1, 'w').date, '');
  const many = []; for (let i = 0; i < 100; i++) many.push({ zh: '字' + i, es: 'x' });
  assert.strictEqual(C('lsumBuild')({ grammar: 'A', vocab: many }, {}, '2026-12-21', 1, 'w').vocab.length, 60);
  const gs = []; for (let i = 0; i < 20; i++) gs.push('點' + i);
  assert.strictEqual(C('lsumBuild')({ grammar: gs.join('＋'), vocab: [] }, {}, '2026-12-21', 1, 'w').points.length, 12);
});
test('lsumParseManual：# 語法點、例句三欄、單字；例句在語法點前會報錯', () => {
  const r = C('lsumParseManual')('# 把字句\n我把書放好。｜Puse el libro.｜I put it.\n被字句\n他被罵了。｜Lo regañaron.', '書｜libro｜book\n桌子|mesa');
  assert.strictEqual(r.errors.length, 0);
  assert.strictEqual(JSON.stringify(r.clean.points.map(p => [p.n, p.ex.length])), '[["把字句",1],["被字句",1]]');
  assert.strictEqual(r.clean.vocab.length, 2);
  assert.ok(C('lsumParseManual')('我愛你｜Te quiero', '').errors.length > 0);
  assert.strictEqual(C('lsumParseManual')('', '').clean, null);
});
test('lsumList：日期新到舊，同一天看建立時間；壞資料不會壞', () => {
  const l = C('lsumList')({ a: { date: '2026-12-01', createdAt: 1, points: [{ n: 'A', ex: [] }], vocab: [] }, b: { date: '2026-12-20', createdAt: 1, points: [{ n: 'A', ex: [] }], vocab: [] }, c: { date: '2026-12-20', createdAt: 5, points: [{ n: 'A', ex: [] }], vocab: [] }, d: null, e: 'x' });
  assert.strictEqual(l.map(x => x.id).join(''), 'cba');
});
test('課後摘要與作業提醒的文字：四種語言都有，沒有缺的 key', () => {
  const I = C('LSUM_I18N'); Object.keys(I.es).forEach(k => ['en', 'tc', 'sc'].forEach(L => assert.ok(I[L][k], L + ' 缺 ' + k)));
  assert.ok(C('lsumT')('tc', 'hwRemind', { n: 2 }).indexOf('2') > -1);
});

console.log('\n年度回顧');
vm.runInContext(fs.readFileSync(path.join(root, 'portal-recap.js'), 'utf8'), ctx);
(() => {
  const at = iso => Date.parse(iso);
  const base = { student: { name: 'María', log: [{ d: '2025-12-30', p: '去年' }, { d: '2026-05-03', p: 'B' }, { d: '2026-01-10', p: 'A' }, { d: '2026-05-20', p: 'C' }, { d: '2026-12-10', p: 'Z' }, { d: '2026-06-01', p: '  ' }] },
    hwDocs: { a: { status: 'graded', assignedAt: at('2026-03-01') }, b: { status: 'submitted', assignedAt: at('2026-04-01') }, c: { status: 'todo', assignedAt: at('2026-12-01') }, d: { status: 'graded', assignedAt: at('2025-06-01') } },
    list: { words: [{ zh: '茶', t: at('2026-02-01') }, { zh: '書', t: at('2025-02-01') }], points: [{ n: '把', t: at('2026-02-01') }] },
    placements: [{ ts: at('2026-03-01'), cefr: 'A1', right: 10, total: 20 }, { ts: at('2026-10-01'), cefr: 'A2', right: 37, total: 48 }, { ts: at('2025-10-01'), cefr: 'B1', right: 1, total: 2 }] };
  const d = C('recapData')(base), id = s => String(s);
  test('只算 2026 的上課紀錄，空白的不算；最活躍月份', () => assert.strictEqual(J([d.lessons, d.bestMonth]), J([4, 5])));
  test('第一筆與最後一筆上課紀錄', () => assert.strictEqual(J([d.first.p, d.last.p]), J(['A', 'Z'])));
  test('作業：交出和已批改算完成，只算今年發的', () => assert.strictEqual(J([d.done, d.todo]), J([2, 1])));
  test('單字、語法點只算今年的', () => assert.strictEqual(J([d.words, d.points]), J([1, 1])));
  test('測驗：今年最後一次', () => assert.strictEqual(d.test.cefr, 'A2'));
  test('年份用台灣時間：UTC 12/31 20:00 已經是隔年', () => assert.strictEqual(C('recapYearOf')(at('2025-12-31T20:00:00Z')), 2026));
  test('八頁齊全，西文與英文都有 Ben 的話', () => {
    const es = C('recapPages')(d, 'es', id, id), en = C('recapPages')(d, 'en', id, id);
    assert.strictEqual(es.length, 8); assert.strictEqual(en.length, 8);
    assert.ok(es[6].includes('¡Este año\nte has esforzado mucho!')); assert.ok(en[6].includes('You worked\nreally hard this year!'));
  });
  test('沒做測驗：寫沒有', () => {
    const p = C('recapPages')(C('recapData')(Object.assign({}, base, { placements: [] })), 'es', id, id).join('');
    assert.ok(p.includes('Este año no hiciste\nla prueba de nivel'));
  });
  test('繁、簡也有八頁，月份寫「N月」，沒有西文', () => {
    const tc = C('recapPages')(d, 'tc', id, id).join(''), sc = C('recapPages')(d, 'sc', id, id).join('');
    assert.strictEqual(C('recapPages')(d, 'tc', id, id).length, 8);
    assert.ok(tc.includes('中文回顧') && sc.includes('中文回顾') && /最多的月份：\d+月/.test(tc));
    assert.ok(!/clases|Tareas|Nivel/.test(tc + sc));
  });
  test('測驗資料讀取失敗：不顯示測驗頁，不會誤寫成沒做', () => {
    const p = C('recapPages')(C('recapData')(Object.assign({}, base, { placements: null })), 'es', id, id);
    assert.strictEqual(p.length, 7); assert.ok(!p.join('').includes('prueba de nivel'));
  });
  test('完全沒資料也不會壞：開場、作業、測驗、Ben、總結', () => {
    assert.strictEqual(C('recapPages')(C('recapData')({ student: {}, placements: [] }), 'en', id, id).length, 5);
  });
})();

console.log('\n單字卡');
test('單字池：合併作業和課後摘要，隱藏的字不放', () => {
  const p = C('cardPool')([{ zh: '下雨', es: 'llover' }, { zh: '書', es: 'libro' }], [{ vocab: [{ zh: '下雨', en: 'rain' }, { zh: '餐廳', es: 'restaurante' }] }], ['書']);
  assert.strictEqual(J(p), J([{ zh: '下雨', py: '', es: 'llover', en: 'rain' }, { zh: '餐廳', py: '', es: 'restaurante', en: '' }]));
});
test('抽字：沒抽過的優先，不夠才補最久以前的；不會重複', () => {
  const pool = ['一', '二', '三', '四', '五'].map(zh => ({ zh })), z = a => Array.from(a, w => w.zh);
  assert.deepStrictEqual(z(C('cardPick')(pool, ['一', '二', '三'], 3, [], () => 0)).sort(), ['一', '四', '五'].sort());
  assert.strictEqual(C('cardPick')(pool, [], 3).length, 3);
  assert.deepStrictEqual(z(C('cardPick')(pool.slice(0, 2), [], 3, [], () => 0.99)), ['一', '二']);
  assert.deepStrictEqual(z(C('cardPick')(pool, [], 1, ['一', '二', '三', '四'])), ['五']);
  assert.strictEqual(J(C('cardRemember')(['一', '二'], ['一', '三'])), J(['二', '一', '三']));
});
test('例句：只挑含這個字的，不重複', () => {
  const e = { zh: '因為下雨了。' }, sums = [{ points: [{ ex: [e, { zh: '我吃飯。' }] }] }, { points: [{ ex: [e] }] }];
  assert.strictEqual(C('cardExamples')(sums, '下雨').length, 1);
});

console.log('\n我的旅程');
test('分數：上課、作業、複習、測驗、問卷、留言；每 50 分一站', () => {
  const d = Date.parse('2026-12-21T10:00:00+08:00');   // 週一
  const r = C('jyScore')({ taught: 3, hw: { a: { status: 'submitted' }, b: { status: 'graded' }, c: { status: 'todo' } }, sv: { q: { status: 'submitted' } },
    days: ['2026-12-01', '2026-12-01', '2026-12-02'], tests: [{ ts: d }, { ts: d + 1000 }], wall: [{ ts: d }, { ts: d + 6 * 86400000 }, { ts: d + 7 * 86400000 }] });
  assert.strictEqual(r.total, 30 + 20 + 6 + 10 + 5 + 4);
  assert.deepStrictEqual([r.station, r.into, r.left], [1, 25, 25]);
});
test('里程碑', () => {
  assert.strictEqual(J(C('jyBadges')(60, '2026-06-24', '2026-12-23')), J([['lessons', 10], ['lessons', 50]]));
  assert.strictEqual(J(C('jyBadges')(0, '2025-12-23', '2026-12-23')), J([['years', 1]]));
});
test('人物設定：不合理的值改回預設；四種語言文字齊全', () => {
  assert.strictEqual(J(C('jyBadge')(20)), J({ i: 19, gold: false }));
  assert.strictEqual(J(C('jyBadge')(21)), J({ i: 0, gold: true }));
  assert.strictEqual(J(C('jyAlbum')([2, 22]).slice(0, 3)), J([{ got: false, gold: false }, { got: true, gold: true }, { got: false, gold: false }]));
  assert.strictEqual(J(C('jyAvatarClean')({ skin: 99, hair: 2 })), J({ g: 0 }));   // 舊的造型設定一律當女生
  assert.strictEqual(J(C('jyAvatarClean')({ g: 1 })), J({ g: 1, own: true }));
  assert.strictEqual(J(C('jyLook')({ g: 0 }, 'boy')), J({ g: 1 }));
  assert.strictEqual(J(C('jyLook')({ g: 0, own: true }, 'boy')), J({ g: 0, own: true }));
  assert.strictEqual(J(C('jyLook')({ g: 1 }, 'girl')), J({ g: 1, own: true }));
  assert.strictEqual(J(C('jyLook')(null, '')), J({ g: 0 }));
  assert.strictEqual(J(C('jyAvatarClean')({ g: '1' })), J({ g: 0 }));
  assert.strictEqual(C('jyCharClean')('c2'), 'c2');
  assert.strictEqual(C('jyCharClean')('c9'), '');
  assert.strictEqual(C('jyCharSrc')('c1', 'xx'), 'journey-img/char-c1-front.webp');
  assert.strictEqual(J(C('jyAlong')([[0, 0], [0, 10], [10, 10]], 0.75)), J([5, 10]));
  assert.strictEqual(J(C('jyAlong')([[0, 0], [0, 10]], 2)), J([0, 10]));
  assert.strictEqual(J(C('jyAlong')([[3, 4], [3, 4]], 0.5)), J([3, 4]));
  const keys = Object.keys(ctx.JY_I18N.es).sort();
  ['en', 'tc', 'sc'].forEach(l => assert.strictEqual(J(Object.keys(ctx.JY_I18N[l]).sort()), J(keys)));
});

test('公告：期間、對象、看過、挑最新', () => {
  const A = (o) => Object.assign({ id: 'a', start: '2026-12-01', end: '', to: { all: true }, freq: 'once' }, o);
  const pick = (list, ctx) => (C('annPick')({ list }, Object.assign({ sid: 's1', gids: [], today: '2026-12-24', seen: {} }, ctx)) || {}).id;
  assert.strictEqual(pick([A()]), 'a');
  assert.strictEqual(pick([A({ on: false })]), undefined);
  assert.strictEqual(pick([A({ start: '2026-12-25' })]), undefined);
  assert.strictEqual(pick([A({ end: '2026-12-23' })]), undefined);
  assert.strictEqual(pick([A({ end: '2026-12-24' })]), 'a');
  assert.strictEqual(pick([A({ to: { sids: ['s2'] } })]), undefined);
  assert.strictEqual(pick([A({ to: { sids: ['s1'] } })]), 'a');
  assert.strictEqual(pick([A({ to: { gids: ['g1'] } })], { gids: ['g1'] }), 'a');
  assert.strictEqual(pick([A()], { seen: { a: '2026-12-01' } }), undefined);
  assert.strictEqual(pick([A({ freq: 'daily' })], { seen: { a: '2026-12-23' } }), 'a');
  assert.strictEqual(pick([A({ freq: 'daily' })], { seen: { a: '2026-12-24' } }), undefined);
  assert.strictEqual(pick([A(), A({ id: 'b', start: '2026-12-20' })]), 'b');
});
test('公告：特殊公告每次都算、新的排前面、不進一般公告', () => {
  const A = (o) => Object.assign({ id: 'a', start: '2026-12-01', to: { all: true }, freq: 'once', must: true }, o);
  const cfg = { list: [A(), A({ id: 'b', start: '2026-12-20' }), A({ id: 'c', on: false }), A({ id: 'd', to: { sids: ['s9'] } })] };
  const ctx = { sid: 's1', gids: [], today: '2026-12-24', seen: { a: '2026-12-24', b: '2026-12-24' } };
  assert.strictEqual(C('annMust')(cfg, ctx).map(a => a.id).join(), 'b,a');
  assert.strictEqual(C('annPick')(cfg, Object.assign({}, ctx, { seen: {} })), null);
});
test('公告：語言退回、排版不吃 HTML、連結只收 https', () => {
  const a = { title: { es: 'Hola', en: '', zh: '你好' }, body: { zh: '內文' } };
  assert.strictEqual(C('annText')(a, 'title', 'en').text, 'Hola');
  assert.strictEqual(C('annText')(a, 'title', 'tc').text, '你好');
  assert.strictEqual(C('annText')(a, 'body', 'es').from, 'zh');
  assert.strictEqual(C('annFmt')('**a**\nb\n\n<i>'), '<p><b>a</b><br>b</p><p>&lt;i&gt;</p>');
  assert.strictEqual(C('annUrl')('javascript:alert(1)'), '');
  assert.strictEqual(C('annUrl')('https://x.com/a?b=1&c=2'), 'https://x.com/a?b=1&c=2');
});

console.log('\n使用紀錄');
test('只留最新 500 筆，壞掉的資料丟掉', () => {
  const many = Array.from({ length: 600 }, (_, i) => ({ t: i, k: 'home' }));
  const out = C('actAppend')(many, [{ t: 999, k: 'res' }, null, { k: 'x' }]);
  assert.strictEqual(J([out.length, out[0].t, out[499].k]), J([500, 101, 'res']));
});
test('目前畫面的代號', () => {
  const v = s => C('actView')(s).k;
  assert.strictEqual(J([v({}), v({ journey: true }), v({ learn: true, tab: 'log' }), v({ learn: true, tab: 'review', sub: 'words' }), v({ learn: true, place: true }), v({ board: true, boardTab: 'dm' }), C('actView')({ hw: '把字句' })]),
    J(['home', 'journey', 'learn.log', 'review.words', 'placement', 'board.dm', { k: 'hw', d: '把字句' }]));
});
test('使用紀錄：功能分類和日期起訖', () => {
  assert.strictEqual(J(['open', 'learn.hw', 'hw', 'hwSubmit', 'dmSend', 'board.wall', 'recap', 'zzz'].map(k => C('actKind')(k))), J(['open', 'learn', 'hw', 'hw', 'board', 'board', 'journey', 'other']));
  const now = new Date(2026, 11, 30, 8, 0).getTime(), d = n => new Date(2026, 11, n).getTime();
  assert.strictEqual(J(C('actRange')('today', now)), J([d(30), Infinity]));
  assert.strictEqual(J(C('actRange')('yesterday', now)), J([d(29), d(30)]));
  assert.strictEqual(C('actRange')('7', now)[0], d(24));
  assert.strictEqual(C('actRange')('all', now)[0], 0);
});
test('使用紀錄：綜合總表最新在前、可篩學生和功能、首頁要勾了才列', () => {
  const logs = { a: [{ t: 1, k: 'open' }, { t: 4, k: 'home' }, { t: 3, k: 'hw', d: 'x' }], b: [{ t: 2, k: 'res' }] };
  const m = f => C('actMerge')(logs, Object.assign({ from: 0, to: Infinity }, f)).map(x => x.sid + x.t).join();
  assert.strictEqual(m({}), 'a3,b2,a1');
  assert.strictEqual(m({ sids: ['b'] }), 'b2');
  assert.strictEqual(m({ kinds: ['home', 'hw'] }), 'a4,a3');
  assert.strictEqual(m({ from: 2, to: 3 }), 'b2');
});

console.log('\n' + (failed ? '有 ' + failed + ' 項沒通過（通過 ' + passed + ' 項）' : '全部通過（' + passed + ' 項）') + '\n');
process.exit(failed ? 1 : 0);
