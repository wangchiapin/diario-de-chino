/* Q版人物動畫（學生頁）：某些狀況從右下角冒出來講一句話，約 3 秒後收起；不擋點擊。
   圖在 buddy-img/。中文那行寫繁體，顯示時跟著學生的「中文字」設定轉換（用 index.html 的 esc）。 */
var BUDDY = {
  hello:   { img: 'hello',   a: 'wave',    zh: '你好！', es: '¡Hola!', en: 'Hi!' },
  submit:  { img: 'thanks',  a: 'bow',     zh: '收到了，謝謝！', es: '¡Recibido, gracias!', en: 'Got it, thanks!' },
  good:    { img: 'clap',    a: 'pop',     zh: '太棒了！', es: '¡Excelente!', en: 'Excellent!' },
  top:     { img: 'proud',   a: 'pop',     zh: '好厲害！', es: '¡Qué crack!', en: 'Amazing!' },
  tryon:   { img: 'fight',   a: 'shake',   zh: '加油！', es: '¡Tú puedes!', en: 'You can do it!' },
  know:    { img: 'nod',     a: 'nod',     zh: '對了！', es: '¡Correcto!', en: 'Correct!' },
  notyet:  { img: 'fight',   a: 'shake',   zh: '沒關係，再看一次', es: 'No pasa nada, repásala', en: 'No worries, review it again' },
  done:    { img: 'clap',    a: 'pop',     zh: '做完了，很棒！', es: '¡Terminado, muy bien!', en: 'All done, well done!' },
  chest:   { img: 'cheer',   a: 'jump',    zh: '開到寶箱了！', es: '¡Abriste un cofre!', en: 'You opened a chest!' },
  late:    { img: 'nervous', a: 'shake',   zh: '作業還沒交喔…', es: 'Falta tu tarea…', en: 'Your homework is waiting…' },
  low:     { img: 'shy',     a: 'wave',    zh: '快要上完了喔', es: 'Te quedan pocas clases', en: 'Only a few classes left' },
  idle:    { img: 'sleepy',  a: 'breathe', zh: '好想睡…', es: 'Qué sueño…', en: 'So sleepy…' }
};
/* 批改結果 → 哪一種反應。pct 是 0–100；沒有分數或老師不顯示分數傳 null */
function buddyGrade(pct) { return pct == null ? 'good' : pct >= 90 ? 'top' : pct >= 70 ? 'good' : 'tryon'; }
