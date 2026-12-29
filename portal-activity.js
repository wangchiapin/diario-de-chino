/* 使用紀錄（activity/{sid}）：學生頁記「看了哪一頁、用了什麼功能」，後台「使用紀錄」分頁看。
   每筆只有 t（時間）、k（代號），打開作業／問卷時多一個 d（標題）。不記學生打的字。每人只留最新 ACT_MAX 筆。純計算。 */
const ACT_MAX = 500;
const ACT_GAP = 60000;   // 同一頁一分鐘內來回切，只記一次
const ACT_NAMES = {
  open: '打開學生頁', home: '首頁',
  'learn.log': '我的學習 → 上課紀錄', 'learn.hw': '我的學習 → 作業', 'learn.ability': '我的學習 → 我的能力', 'learn.files': '我的學習 → 教材',
  'review.cards': '複習 → 單字卡', 'review.words': '複習 → 單字總表', 'review.points': '複習 → 語法點總表',
  placement: '分級測驗', 'board.board': '公布欄', 'board.wall': '留言板', 'board.dm': '私訊',
  hw: '看作業', hwSubmit: '交出作業', sv: '看問卷', svSubmit: '交出問卷', wallSend: '發留言', dmSend: '傳私訊',
  journey: '我的旅程', recap: '年度回顧', game: '小遊戲', res: '免費資源'
};
const actName = k => ACT_NAMES[k] || k;
function actClean(log){
  return (Array.isArray(log) ? log : []).filter(x => x && typeof x.t === 'number' && typeof x.k === 'string');
}
function actAppend(log, add){ return actClean(log).concat(actClean(add)).slice(-ACT_MAX); }
/* 目前畫面的代號；順序要跟學生頁 renderHome 判斷的順序一樣 */
function actView(s){
  if(s.hw) return { k: 'hw', d: s.hw };
  if(s.sv) return { k: 'sv', d: s.sv };
  if(s.learn) return { k: s.place ? 'placement' : s.tab === 'review' ? 'review.' + s.sub : 'learn.' + s.tab };
  if(s.board) return { k: 'board.' + s.boardTab };
  return { k: s.journey ? 'journey' : 'home' };
}
/* 後台清單：最後一筆時間、最常用的功能（「打開學生頁」和「首頁」不算）*/
function actSummary(log){
  const list = actClean(log), n = {};
  let last = 0;
  list.forEach(x => { if(x.t > last) last = x.t; if(x.k !== 'open' && x.k !== 'home') n[x.k] = (n[x.k] || 0) + 1; });
  const top = Object.keys(n).sort((a, b) => n[b] - n[a]).slice(0, 3).map(k => ({ k, n: n[k] }));
  return { last, top };
}
