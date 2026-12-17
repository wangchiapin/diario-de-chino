// ===== 學生日誌通知信：作業、問卷、註冊、私訊、能力測驗、年度回顧 =====
// 貼在「跟 Code.gs、MaterialsSync.gs 同一個」Apps Script 專案裡（會用到 Code.gs 的 getAccessToken、fsValueToJs，
// 和既有的指令碼屬性 FIREBASE_PROJECT_ID、MONEYBOOK_UID），然後「部署 → 新增部署作業 → 網頁應用程式」：
//   執行身分＝我、誰可以存取＝所有人。部署後的網址（…/exec）填進學生頁 repo 的 portal-notify.js 的 NT_URL。
// 給老師的信預設寄到部署這支腳本的 Google 信箱；要寄到別的信箱，加指令碼屬性 NOTIFY_TO。
//
// 網址是公開的，所以防亂寄的做法是：
//   1. 收件人一律由這裡自己查（對照表 roster 或老師自己），網頁不能指定收件人，也不能指定信的內容。
//   2. 寄給學生的信：一定要附老師的登入憑證，拿它去讀「只有老師讀得到」的資料，讀得到才寄。
//   3. 寄給老師的信：先到資料庫確認那件事真的剛發生（作業真的交了、私訊真的存在…），同一件事不重寄，每天有上限。

var NT_SITE = 'https://wangchiapin.github.io/diario-de-chino/';
var NT_RECENT = 2 * 3600 * 1000;                         // 只處理兩小時內發生的事
var NT_CAP = { submitted: 40, register: 15, dm: 40, placement: 15 };   // 寄給老師的信，每種每天最多幾封
var NT_TEACHER_ONLY = { assign: 1, graded: 1, survey: 1, confirmed: 1, recap: 1, test: 1 };

function doPost(e) {
  var out;
  try { out = ntHandle_(JSON.parse(e.postData.contents)); }
  catch (err) { console.error(err && err.stack || err); out = { ok: false, error: String(err && err.message || err) }; }
  return ContentService.createTextOutput(JSON.stringify(out)).setMimeType(ContentService.MimeType.JSON);
}

function ntCfg_() {
  var p = PropertiesService.getScriptProperties();
  return { project: p.getProperty('FIREBASE_PROJECT_ID'), tid: p.getProperty('PORTAL_TID') || p.getProperty('MONEYBOOK_UID'),
           to: p.getProperty('NOTIFY_TO') || Session.getEffectiveUser().getEmail() };
}
function ntUrl_(C, path) {
  return 'https://firestore.googleapis.com/v1/projects/' + C.project + '/databases/(default)/documents/portal/' + C.tid + '/' + path;
}
function ntGet_(C, path) {
  var r = UrlFetchApp.fetch(ntUrl_(C, path), { headers: { Authorization: 'Bearer ' + C.token }, muteHttpExceptions: true });
  if (r.getResponseCode() === 404) return null;
  if (r.getResponseCode() !== 200) throw new Error('讀不到資料 (' + r.getResponseCode() + ')');
  return fsValueToJs({ mapValue: { fields: JSON.parse(r.getContentText()).fields || {} } });
}
function ntIsTeacher_(C, idToken) {
  if (typeof idToken !== 'string' || !idToken) return false;
  var r = UrlFetchApp.fetch(ntUrl_(C, 'notes?pageSize=1'), { headers: { Authorization: 'Bearer ' + idToken }, muteHttpExceptions: true });
  return r.getResponseCode() === 200;
}
function ntId_(v) { return typeof v === 'string' && /^[A-Za-z0-9_\-]{1,200}$/.test(v) ? v : null; }
function ntRecent_(ms) { return typeof ms === 'number' && Math.abs(Date.now() - ms) < NT_RECENT; }
function ntSeen_(key) { return !!CacheService.getScriptCache().get(key); }
function ntMark_(key, sec) { CacheService.getScriptCache().put(key, '1', sec || 21600); }

/* 每天的計數（台灣日期）；register 另外記今天已通知過的信箱 */
function ntDay_() {
  var p = PropertiesService.getScriptProperties(), today = Utilities.formatDate(new Date(), 'Asia/Taipei', 'yyyy-MM-dd'), d = null;
  try { d = JSON.parse(p.getProperty('NOTIFY_DAY') || 'null'); } catch (e) {}
  if (!d || d.day !== today) d = { day: today, n: {}, mails: {} };
  return d;
}
function ntSaveDay_(d) { PropertiesService.getScriptProperties().setProperty('NOTIFY_DAY', JSON.stringify(d)); }

function ntSend_(to, subject, body) {
  if (MailApp.getRemainingDailyQuota() < 1) throw new Error('今天 Google 的寄信額度用完了');
  MailApp.sendEmail(to, subject.replace(/[\r\n]+/g, ' '), body, { name: 'Ben · Diario de chino' });
}

function ntStudentMail_(type, lang, name, title, link) {
  var t = !title ? '' : type === 'recap' ? ' ' + title : (lang === 'en' ? ' "' + title + '"' : ' «' + title + '»');   // recap 的 title 是年份
  var M = {
    es: {
      assign:    ['📚 Tienes una tarea nueva de chino', 'Ben te envió una tarea nueva' + t + '. Puedes hacerla aquí:'],
      graded:    ['✅ Ben ya corrigió tu tarea', 'Ben ya corrigió tu tarea' + t + '. Puedes verla aquí:'],
      survey:    ['📝 Ben te envió una encuesta', 'Ben te envió una encuesta. Me ayudaría mucho si la contestas aquí:'],
      recap:     ['🎉 Tu' + t + ' en chino ya está listo', 'Te preparé un resumen de todo lo que hiciste este año con el chino. Míralo aquí:'],
      confirmed: ['🎉 Ya puedes entrar a tu Diario de chino', 'Tu cuenta ya está lista. Puedes entrar aquí:'],
      hi: '¡Hola ' + name + '!'
    },
    en: {
      assign:    ['📚 You have new Chinese homework', 'Ben sent you new homework' + t + '. You can do it here:'],
      graded:    ['✅ Ben has graded your homework', 'Ben has graded your homework' + t + '. You can see it here:'],
      survey:    ['📝 Ben sent you a survey', 'Ben sent you a survey. It would help a lot if you could answer it here:'],
      recap:     ['🎉 Your' + t + ' in Chinese is ready', 'I put together a recap of everything you did with your Chinese this year. Take a look here:'],
      confirmed: ['🎉 Your Chinese diary is ready', 'Your account is ready. You can log in here:'],
      hi: 'Hi ' + name + '!'
    }
  }[lang === 'en' ? 'en' : 'es'];
  return { subject: M[type][0], body: M.hi + '\n\n' + M[type][1] + '\n' + link + '\n\nBen' };
}

function ntHandle_(q) {
  var type = q && q.type, C = ntCfg_();
  if (!NT_TEACHER_ONLY[type] && !NT_CAP[type]) return { ok: false, error: 'unknown' };
  if (NT_TEACHER_ONLY[type] && !ntIsTeacher_(C, q.token)) return { ok: false, error: '驗證不到老師的登入，請重新登入後台再試' };
  if (type === 'test') { ntSend_(C.to, '【學生日誌】測試信', '收到這封就代表通知信設定好了。'); return { ok: true, sent: 1 }; }
  var lock = LockService.getScriptLock();
  lock.waitLock(25000);
  try {
    C.token = getAccessToken();
    var on = ntGet_(C, 'config/notify') || {};
    if (on[type] === false) return { ok: true, sent: 0, off: true };
    return NT_TEACHER_ONLY[type] ? ntToStudents_(C, q) : ntToTeacher_(C, q);
  } finally { lock.releaseLock(); }
}

function ntToStudents_(C, q) {
  var type = q.type, sids = (Array.isArray(q.sids) ? q.sids : []).slice(0, 100), sent = 0, failed = [];
  sids.forEach(function (raw) {
    var sid = ntId_(raw); if (!sid) return;
    var r = null;
    try {
      r = ntGet_(C, 'roster/' + sid);
      if (!r || !r.email) { failed.push({ sid: sid, why: '沒有電子郵件' }); return; }
      var s = ntGet_(C, 'students/' + sid);
      if (!s || s.archived === true) { failed.push({ sid: sid, why: '這位學生已停用' }); return; }
      var title = '', key, link = NT_SITE + '?t=' + C.tid;
      if (type === 'assign' || type === 'graded') {
        var wid = ntId_(q.wid), d = wid && ntGet_(C, 'students/' + sid + '/hw/' + wid);
        var when = d && (type === 'assign' ? d.assignedAt : d.review && d.review.gradedAt);
        if (!d || d.status !== (type === 'assign' ? 'todo' : 'graded') || !ntRecent_(when)) { failed.push({ sid: sid, why: '查不到這份作業' }); return; }
        title = (q && r.mailLang === 'en' && d.titleEn) || d.title || '';
        key = type + ':' + sid + ':' + wid + ':' + (type === 'assign' ? d.assignedAt : d.submittedAt);
      } else if (type === 'survey') {
        var rid = ntId_(q.rid), v = rid && ntGet_(C, 'students/' + sid + '/sv/' + rid);
        if (!v || !ntRecent_(v.assignedAt)) { failed.push({ sid: sid, why: '查不到這份問卷' }); return; }
        key = 'survey:' + sid + ':' + rid;
      } else if (type === 'recap') {
        var rc = r.recap;
        if (!rc || rc.on !== true || !/^20\d\d$/.test(String(rc.year)) || s.group) { failed.push({ sid: sid, why: '這位學生的年度回顧還沒發布' }); return; }
        if (rc.mailed === true) return;
        title = String(rc.year);
        key = 'recap:' + sid + ':' + rc.year;
      } else {
        if (!ntRecent_(r.updatedAt)) { failed.push({ sid: sid, why: '查不到這次確認' }); return; }
        key = 'confirmed:' + sid + ':' + r.email;
      }
      if (ntSeen_(key)) return;
      var m = ntStudentMail_(type, r.mailLang, r.name || s.name || '', title, link);
      ntSend_(r.email, m.subject, m.body);
      ntMark_(key); sent++;
    } catch (err) { failed.push({ sid: sid, why: String(err && err.message || err) }); }
  });
  return { ok: !failed.length, sent: sent, failed: failed };
}

function ntToTeacher_(C, q) {
  var type = q.type, day = ntDay_(), id = ntId_(q.id), subject, body, key, after = function () {};
  if ((day.n[type] || 0) >= NT_CAP[type]) return { ok: true, sent: 0, capped: true };
  var admin = '\n\n開後台：' + NT_SITE + 'admin.html';
  if (type === 'submitted') {
    var sid = ntId_(q.sid), d = sid && id && ntGet_(C, 'students/' + sid + '/hw/' + id);
    if (!d || d.status !== 'submitted' || !ntRecent_(d.submittedAt)) return { ok: false };
    var s = ntGet_(C, 'students/' + sid) || {};
    key = 'submitted:' + sid + ':' + id + ':' + d.submittedAt;
    subject = '【學生日誌】' + (s.name || '學生') + ' 交作業了';
    body = (s.name || '學生') + ' 交了「' + (d.title || '作業') + '」，等你批改。' + admin;
  } else if (type === 'register') {
    var rq = id && ntGet_(C, 'requests/' + id);
    if (!rq || !rq.email || !ntRecent_(rq.at)) return { ok: false };
    if (day.mails[rq.email]) return { ok: true, sent: 0 };
    key = 'register:' + id;
    subject = '【學生日誌】有新學生註冊，等你確認';
    body = rq.email + ' 註冊了學生日誌並驗證了信箱。\n到後台「學生」分頁最上面，選他是哪位學生、按「確認」，他才進得去。' + admin;
    after = function () { day.mails[rq.email] = 1; };
  } else if (type === 'dm') {
    var m = id && ntGet_(C, 'dm/' + id);
    if (!m || m.from !== 's' || !ntId_(m.sid) || !ntRecent_(m.ts)) return { ok: false };
    key = 'dm:' + m.sid;
    var st = ntGet_(C, 'students/' + m.sid) || {};
    subject = '【學生日誌】' + (st.name || '學生') + ' 私訊你';
    body = (st.name || '學生') + ' 說：\n\n' + String(m.text || '').slice(0, 1000) + '\n\n（他 10 分鐘內再傳的不會另外寄信）' + admin;
  } else {
    var p = id && ntGet_(C, 'placements/' + id);
    if (!p || !ntRecent_(p.ts)) return { ok: false };
    key = 'placement:' + id;
    subject = '【學生日誌】' + (p.name || '有人') + ' 做完能力測驗';
    body = '名字：' + (p.name || '（沒填）') + '\n程度：' + (p.cefr || '—') + (p.tocfl ? '（TOCFL ' + p.tocfl + '）' : '') +
      '\n答對：' + p.right + ' / ' + p.total + '（' + (p.mode === 'full' ? '完整版' : '快速版') + '）\n來源：' + (p.src === 'web' ? '公開連結，可能是新學生' : '你的學生，從學生頁做的') + admin;
  }
  if (ntSeen_(key)) return { ok: true, sent: 0 };
  ntSend_(C.to, subject, body);
  ntMark_(key, type === 'dm' ? 600 : 21600);
  after(); day.n[type] = (day.n[type] || 0) + 1; ntSaveDay_(day);
  return { ok: true, sent: 1 };
}

// 第一次設定時，在編輯器裡選這個函式按「執行」：會跳出授權，並寄一封測試信給你。
function testNotifyMail() {
  getAccessToken();
  ntSend_(ntCfg_().to, '【學生日誌】測試信', '收到這封就代表寄信的權限沒問題了。');
}
