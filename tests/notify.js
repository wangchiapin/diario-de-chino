// 通知：WhatsApp 連結的純函式，和 apps-script/Notify.gs（Google 服務全部用假的）。用法：node tests/notify.js
const fs = require('fs'), vm = require('vm'), path = require('path');
const root = path.join(__dirname, '..');
let bad = 0, n = 0;
const ok = (name, c) => { n++; if (!c) { bad++; console.log('✗ ' + name); } else console.log('✓ ' + name); };

const F = {}; vm.createContext(F); vm.runInContext(fs.readFileSync(root + '/portal-notify.js', 'utf8'), F);
ok('電腦開網頁版', F.ntWaUrl('5215512345678', 'hola', 'Windows NT 10.0 Chrome', 0).startsWith('https://web.whatsapp.com/send?phone=5215512345678&text='));
ok('手機開 wa.me', F.ntWaUrl('34600', 'hola', 'iPhone', 5).startsWith('https://wa.me/34600?text='));
ok('號碼只留數字', F.ntPhone({ wa: '+52 55-1234 5678' }) === '525512345678');
ok('沒填就用訂閱簿的號碼', F.ntPhone({ subWa: '+34 600 111 222' }) === '34600111222');
ok('西文字串', F.ntWaText('graded', {}, 'María', '把字句', 'L') === '¡Hola María! Ya corregí tu tarea «把字句». Puedes verla en tu Diario de chino.');
ok('英文字串', F.ntWaText('assign', { mailLang: 'en' }, 'Tom', '', 'L') === 'Hi Tom! I sent you new homework. You can find it in your Chinese diary.');
['es', 'en'].forEach(l => ['assign', 'graded', 'survey', 'recap', 'confirmed', 'late'].forEach(k => ok(l + ' ' + k + ' 網址', F.ntWaText(k, { mailLang: l }, 'A', 't', '§').includes('§') === !['assign', 'graded'].includes(k))));
const D = 86400000, now = 1e12;
ok('只列未交滿 3 天', F.ntLateList(['a'], { a: { x: { status: 'todo', assignedAt: now - 4 * D }, y: { status: 'todo', assignedAt: now - 2 * D }, z: { status: 'submitted', assignedAt: now - 9 * D } } }, now).map(x => x.wid).join() === 'x');

const fsv = v => typeof v === 'string' ? { stringValue: v } : typeof v === 'number' ? { integerValue: String(v) } : typeof v === 'boolean' ? { booleanValue: v } : { mapValue: { fields: Object.fromEntries(Object.entries(v).map(([k, x]) => [k, fsv(x)])) } };
function make() {
  const db = {}, mails = [], props = { FIREBASE_PROJECT_ID: 'p', MONEYBOOK_UID: 'T' }, cache = {};
  let failMail = false;
  const C = {
    console: { error() {} },
    PropertiesService: { getScriptProperties: () => ({ getProperty: k => props[k] || null, setProperty: (k, v) => { props[k] = v; } }) },
    CacheService: { getScriptCache: () => ({ get: k => cache[k] || null, put: (k, v) => { cache[k] = v; } }) },
    LockService: { getScriptLock: () => ({ waitLock() {}, releaseLock() {} }) },
    Session: { getEffectiveUser: () => ({ getEmail: () => 'ben@x.com' }) },
    Utilities: { formatDate: () => '2026-12-16' },
    ContentService: { MimeType: {}, createTextOutput: s => ({ s, setMimeType() { return this; } }) },
    MailApp: { getRemainingDailyQuota: () => 100, sendEmail: (to, subject, body) => { if (failMail) throw new Error('boom'); mails.push({ to, subject, body }); } },
    UrlFetchApp: { fetch: (url, o) => {
      const p = url.split('/documents/portal/T/')[1], t = o.headers.Authorization;
      let code = 200, body = {};
      if (p.startsWith('notes')) code = t === 'Bearer teacher' ? 200 : 403;
      else if (p in db) body = { fields: fsv(db[p]).mapValue.fields };
      else code = 404;
      return { getResponseCode: () => code, getContentText: () => JSON.stringify(body) };
    } },
    getAccessToken: () => 'svc',
    fsValueToJs: function conv(v) {
      if (v.stringValue !== undefined) return v.stringValue;
      if (v.integerValue !== undefined) return Number(v.integerValue);
      if (v.booleanValue !== undefined) return v.booleanValue;
      return Object.fromEntries(Object.entries((v.mapValue.fields) || {}).map(([k, x]) => [k, conv(x)]));
    }
  };
  vm.createContext(C); vm.runInContext(fs.readFileSync(root + '/apps-script/Notify.gs', 'utf8'), C);
  return { db, mails, fail: b => { failMail = b; }, post: q => JSON.parse(C.doPost({ postData: { contents: JSON.stringify(q) } }).s) };
}
const t = Date.now();
let e = make();
Object.assign(e.db, { 'roster/s1': { email: 'maria@x.com', name: 'María', updatedAt: t }, 'students/s1': { name: 'María' }, 'students/s1/hw/w1': { status: 'todo', assignedAt: t, title: '把字句' } });
let q = { type: 'assign', sids: ['s1'], wid: 'w1' };
ok('沒有老師憑證：不寄', !e.post(q).ok && e.mails.length === 0);
ok('假的憑證：不寄', !e.post({ ...q, token: 'fake' }).ok && e.mails.length === 0);
ok('測試信沒憑證：不寄', !e.post({ type: 'test' }).ok && e.mails.length === 0);
ok('未知類型：不寄', !e.post({ type: 'spam', to: 'a@b.c' }).ok);
q.token = 'teacher';
ok('老師發作業：寄給對照表的信箱', e.post({ ...q, to: 'evil@x.com' }).sent === 1 && e.mails[0].to === 'maria@x.com');
ok('信裡有作業名稱和連結', e.mails[0].body.includes('«把字句»') && e.mails[0].body.includes('?t=T'));
ok('同一件事再打一次：不重寄', e.post(q).sent === 0 && e.mails.length === 1);
e.db['students/s1/hw/w1'] = { status: 'graded', submittedAt: t, title: '把字句', review: { gradedAt: t } };
e.db['roster/s1'].mailLang = 'en';
ok('批改完：英文學生收英文', e.post({ ...q, type: 'graded' }).sent === 1 && e.mails[1].subject.includes('graded'));
e.db['students/s1/sv/r1'] = { assignedAt: t };
ok('問卷', e.post({ type: 'survey', sids: ['s1'], rid: 'r1', token: 'teacher' }).sent === 1);
ok('確認註冊', e.post({ type: 'confirmed', sids: ['s1'], token: 'teacher' }).sent === 1);
e.db['students/s2'] = {};
ok('學生沒信箱：回報沒寄成功', e.post({ type: 'survey', sids: ['s2'], rid: 'r1', token: 'teacher' }).failed[0].why === '沒有電子郵件');
e.db['config/notify'] = { survey: false };
ok('後台關掉的通知：不寄', e.post({ type: 'survey', sids: ['s1'], rid: 'r1', token: 'teacher' }).off === true);

e = make();
Object.assign(e.db, { 'roster/s1': { email: 'maria@x.com', name: 'María', recap: { year: 2026, on: false } }, 'students/s1': { name: 'María' } });
let rq = { type: 'recap', sids: ['s1'], token: 'teacher' };
ok('年度回顧還沒發布：不寄', !e.post(rq).ok && e.mails.length === 0);
e.db['roster/s1'].recap.on = true;
ok('年度回顧沒有老師憑證：不寄', !e.post({ type: 'recap', sids: ['s1'] }).ok && e.mails.length === 0);
ok('年度回顧：西文信', e.post(rq).sent === 1 && e.mails[0].subject === '🎉 Tu 2026 en chino ya está listo' && e.mails[0].body.includes('?t=T'));
ok('年度回顧再按一次：不重寄', e.post(rq).sent === 0 && e.mails.length === 1);
e = make();
Object.assign(e.db, { 'roster/s1': { email: 'tom@x.com', name: 'Tom', mailLang: 'en', recap: { year: 2026, on: true } }, 'students/s1': {} });
ok('年度回顧：英文信', e.post(rq).sent === 1 && e.mails[0].subject === '🎉 Your 2026 in Chinese is ready');
e = make();
Object.assign(e.db, { 'roster/s1': { email: 'tom@x.com', recap: { year: 2026, on: true, mailed: true } }, 'students/s1': {} });
ok('年度回顧已標記寄過：不重寄', e.post(rq).sent === 0 && e.mails.length === 0);
ok('年度回顧 WhatsApp 字串', F.ntWaText('recap', {}, 'María', '', 'L') === '¡Hola María! Te preparé un resumen de todo lo que hiciste este año con el chino. Míralo aquí 👉 L');

e = make();
ok('亂報「交作業」：不寄', !e.post({ type: 'submitted', sid: 's1', id: 'nope' }).ok && e.mails.length === 0);
e.db['students/s1'] = { name: 'María' };
e.db['students/s1/hw/w1'] = { status: 'submitted', submittedAt: t, title: '把字句' };
ok('真的交作業：寄給老師', e.post({ type: 'submitted', sid: 's1', id: 'w1' }).sent === 1 && e.mails[0].to === 'ben@x.com');
ok('交作業重打：不重寄', e.post({ type: 'submitted', sid: 's1', id: 'w1' }).sent === 0);
e.db['students/s1/hw/w2'] = { status: 'submitted', submittedAt: t - 5 * 3600e3 };
ok('很久以前交的：不寄', !e.post({ type: 'submitted', sid: 's1', id: 'w2' }).ok);
ok('路徑亂塞：不寄', !e.post({ type: 'submitted', sid: '../x', id: 'w1' }).ok);
e.db['requests/u1'] = { email: 'new@x.com', at: t };
ok('新註冊', e.post({ type: 'register', id: 'u1' }).sent === 1);
ok('同一個信箱今天再來：不重寄', e.post({ type: 'register', id: 'u1' }).sent === 0);
e.db['dm/m1'] = { from: 's', sid: 's1', ts: t, text: '老師你好' };
e.db['dm/m2'] = { from: 's', sid: 's1', ts: t, text: '還有一句' };
e.db['dm/m3'] = { from: 't', sid: 's1', ts: t, text: '我回你' };
ok('學生私訊：信裡有內容', e.post({ type: 'dm', id: 'm1' }).sent === 1 && e.mails.at(-1).body.includes('老師你好'));
ok('10 分鐘內第二則：不寄', e.post({ type: 'dm', id: 'm2' }).sent === 0);
ok('老師自己回的：不寄', !e.post({ type: 'dm', id: 'm3' }).ok);
let sent = 0;
for (let i = 0; i < 25; i++) { e.db['placements/p' + i] = { ts: t, name: 'A' + i, cefr: 'A2', right: 10, total: 20, src: 'web' }; sent += e.post({ type: 'placement', id: 'p' + i }).sent || 0; }
ok('能力測驗一天最多 15 封', sent === 15);
e = make(); e.fail(true);
Object.assign(e.db, { 'roster/s1': { email: 'a@x.com', updatedAt: t }, 'students/s1': {} });
ok('Google 寄信壞掉：回報失敗、不當掉', e.post({ type: 'confirmed', sids: ['s1'], token: 'teacher' }).failed[0].why === 'boom');
console.log(`\n${n - bad}/${n} 通過`); process.exit(bad ? 1 : 0);
