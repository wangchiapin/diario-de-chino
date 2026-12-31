/* =====================================================================
   通知（學生頁、學生日誌管理後台、獨立能力測驗頁都會載入）
   - Email：交給 Apps Script 寄（apps-script/Notify.gs）。NT_URL 是空的就完全不動作。
   - WhatsApp：半自動，只產生「字已經打好」的連結，老師自己按送出。
   通知失敗絕對不能影響原本的功能：這裡的函式都不會丟出錯誤。
===================================================================== */
var NT_URL = 'https://script.google.com/macros/s/AKfycbxlP3QhsVtmt1cigMOyQbQN5HlKOb2roKeaxpJZlB2DT5JW5GPB3bL8ZVEl9X2TA8YEjQ/exec';   // Apps Script 部署後的網址（https://script.google.com/macros/s/…/exec）
function ntUrl() { return typeof window !== 'undefined' && window.__ntUrl !== undefined ? window.__ntUrl : NT_URL; }

/* 學生頁用：告訴腳本「剛剛發生了這件事」，不等回覆 */
function ntPing(data) {
  try {
    if (!ntUrl()) return;
    fetch(ntUrl(), { method: 'POST', mode: 'no-cors', keepalive: true, headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify(data) }).catch(function () {});
  } catch (e) {}
}
/* 後台用：等回覆，才能告訴老師信有沒有寄出去 */
function ntCall(data) {
  return fetch(ntUrl(), { method: 'POST', headers: { 'Content-Type': 'text/plain;charset=utf-8' }, body: JSON.stringify(data) })
    .then(function (r) { return r.json(); });
}

var NT_EVENTS = [
  ['assign',    '發作業',           '學生',  'Email＋WhatsApp 按鈕'],
  ['graded',    '批改完作業',       '學生',  'Email＋WhatsApp 按鈕'],
  ['survey',    '發問卷',           '學生',  'Email＋WhatsApp 按鈕'],
  ['confirmed', '確認學生的註冊',   '學生',  'Email＋WhatsApp 按鈕'],
  ['recap',     '發布年度回顧',     '學生',  'Email＋WhatsApp 按鈕'],
  ['late',      '作業 3 天還沒交',  '學生',  '只有 WhatsApp 按鈕'],
  ['submitted', '學生交作業',       '你',    'Email'],
  ['register',  '新學生註冊',       '你',    'Email'],
  ['dm',        '學生私訊你',       '你',    'Email（10 分鐘內只寄一封）'],
  ['placement', '有人做完能力測驗', '你',    'Email']
];

var NT_WA_TEXT = {
  es: {
    assign: '¡Hola {name}! Te envié una tarea nueva{t}. La encuentras en tu Diario de chino.',
    graded: '¡Hola {name}! Ya corregí tu tarea{t}. Puedes verla en tu Diario de chino.',
    survey: '¡Hola {name}! Te envié una encuesta. Me ayudaría mucho si la contestas aquí 👉 {link}',
    recap: '¡Hola {name}! Te preparé un resumen de todo lo que hiciste este año con el chino. Míralo aquí 👉 {link}',
    confirmed: '¡Hola {name}! Tu cuenta del Diario de chino ya está lista. Puedes entrar aquí 👉 {link}',
    late: '¡Hola {name}! Solo te recuerdo que tienes pendiente la tarea{t}. Cuando puedas, la haces aquí 👉 {link}'
  },
  en: {
    assign: 'Hi {name}! I sent you new homework{t}. You can find it in your Chinese diary.',
    graded: 'Hi {name}! I graded your homework{t}. You can see it in your Chinese diary.',
    survey: 'Hi {name}! I sent you a survey. It would help a lot if you could answer it here 👉 {link}',
    recap: 'Hi {name}! I put together a recap of everything you did with your Chinese this year. Take a look here 👉 {link}',
    confirmed: 'Hi {name}! Your Chinese diary account is ready. You can log in here 👉 {link}',
    late: 'Hi {name}! Just a reminder that you still have this homework{t}. Whenever you can, do it here 👉 {link}'
  }
};
function ntLang(r) { return r && r.mailLang === 'en' ? 'en' : 'es'; }
function ntPhone(r) { return String((r && (r.wa || r.subWa)) || '').replace(/\D/g, ''); }
function ntWaText(kind, r, name, title, link) {
  var l = ntLang(r), t = title ? (l === 'en' ? ' "' + title + '"' : ' «' + title + '»') : '';
  var v = { name: name || '', t: t, link: link };
  return NT_WA_TEXT[l][kind].replace(/\{(\w+)\}/g, function (m, k) { return v[k]; });
}
/* 群組訊息：不寫個人名字。wa.me 不帶號碼＝打開 WhatsApp 讓老師自己點要傳到哪個群組 */
var NT_WA_GROUP = {
  es: '¡Hola a todos! Les envié una tarea nueva{t}. La encuentran en su Diario de chino 👉 {link}',
  en: 'Hi everyone! I sent you new homework{t}. You can find it in your Chinese diary 👉 {link}'
};
function ntWaGroupUrl(lang, title, link) {
  var l = lang === 'en' ? 'en' : 'es', t = title ? (l === 'en' ? ' "' + title + '"' : ' «' + title + '»') : '';
  return 'https://wa.me/?text=' + encodeURIComponent(NT_WA_GROUP[l].replace('{t}', t).replace('{link}', link));
}
/* 「傳訊息」分頁：老師自己打的話。{名字}／{name} 換成學生名字（名字後面的括號註記，例如 (MX)，不帶） */
function ntMsgName(name) { var s = String(name || ''); return s.replace(/\s*[（(][^（()）]*[）)]\s*$/, '').trim() || s; }
function ntMsgText(tpl, name) {
  var n = ntMsgName(name);
  return String(tpl || '').replace(/[{｛]\s*(名字|name|nombre)\s*[}｝]/gi, function () { return n; });
}
/* 電腦開 WhatsApp 網頁版，手機開 app */
function ntWaUrl(phone, text, ua, touch) {
  var mobile = /Android|iPhone|iPad|iPod/i.test(ua || '') || (/Macintosh/.test(ua || '') && touch > 1);
  return mobile ? 'https://wa.me/' + phone + '?text=' + encodeURIComponent(text)
                : 'https://web.whatsapp.com/send?phone=' + phone + '&text=' + encodeURIComponent(text);
}
function ntLateList(active, hw, now) {
  var out = [];
  active.forEach(function (sid) {
    Object.keys(hw[sid] || {}).forEach(function (wid) {
      var d = hw[sid][wid];
      if (d.status === 'todo' && d.assignedAt && now - d.assignedAt >= 3 * 86400000) out.push({ sid: sid, wid: wid, title: d.title || '', days: Math.floor((now - d.assignedAt) / 86400000) });
    });
  });
  return out.sort(function (a, b) { return b.days - a.days; });
}
