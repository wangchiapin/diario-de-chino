/* =====================================================================
   我的旅程（Mi camino）：分數、站數、地圖、Q 版人物
   這個檔案只有計算和畫 SVG，不碰 Firebase；tests/run.js 會單獨測。
   分數全部用現有紀錄即時算，不另外存分數。只有「複習過哪幾天」和人物長相存在
   portal/{老師uid}/journey/{學生代號}：{ v:1, avatar:{…}, days:['YYYY-MM-DD'], updatedAt }
===================================================================== */
var JY_PTS = { lesson: 10, hw: 10, review: 3, test: 10, sv: 5, wall: 2 };
var JY_STEP = 50;          // 每幾分一站
var JY_REVIEW_MIN = 5;     // 一天翻完幾張才算複習過（字不到 5 個就整副翻完）
var JY_MAX_DAYS = 3000;
/* Gemini 生的風景（去掉草地底色的小圖）：招牌名稱 → [檔名, 寬, 高, 路另一側的小景, 寬, 高]。沒有圖的場景用程式畫的房子和樹 */
var JY_IMG = {
  '夜市': ['journey-img/nightmarket.webp', 120, 110, 'journey-img/nightmarket-side.webp', 84, 74],
  '早餐店': ['journey-img/breakfast.webp', 120, 186, 'journey-img/breakfast-side.webp', 84, 151],
  '台北101': ['journey-img/101.webp', 42, 165, 'journey-img/101-side.webp', 84, 80],
  '手搖飲': ['journey-img/drinks.webp', 120, 136, 'journey-img/drinks-side.webp', 84, 91],
  '總統府': ['journey-img/president.webp', 120, 121, 'journey-img/president-side.webp', 84, 67],
  '便利商店': ['journey-img/store.webp', 120, 103, 'journey-img/store-side.webp', 84, 81],
  '捷運站': ['journey-img/metro.webp', 120, 95, 'journey-img/metro-side.webp', 84, 86],
  '廟': ['journey-img/temple.webp', 120, 119, 'journey-img/temple-side.webp', 84, 79],
  '中正紀念堂': ['journey-img/memorial.webp', 120, 121, 'journey-img/memorial-side.webp', 84, 76],
  '傳統市場': ['journey-img/market.webp', 120, 121, 'journey-img/market-side.webp', 84, 66],
  '麵店': ['journey-img/noodles.webp', 120, 135, 'journey-img/noodles-side.webp', 84, 79],
  '機車行': ['journey-img/scooter.webp', 120, 135, 'journey-img/scooter-side.webp', 84, 77],
  '紅綠燈': ['journey-img/trafficlight.webp', 72, 165, 'journey-img/trafficlight-side.webp', 70, 86],
  '珍珠奶茶': ['journey-img/bubbletea.webp', 82, 140, 'journey-img/bubbletea-side.webp', 84, 74],
  '藍白拖': ['journey-img/slippers.webp', 120, 72, 'journey-img/slippers-side.webp', 84, 73],
  '茄芷袋': ['journey-img/totebag.webp', 112, 120, 'journey-img/totebag-side.webp', 84, 66],
  '台灣黑熊': ['journey-img/bear.webp', 104, 127, 'journey-img/bear-side.webp', 84, 96]
};

function jyWeek(ts) {   // 那一週的星期一（台灣時間）
  var d = new Date(ts + 8 * 3600000), back = (d.getUTCDay() + 6) % 7;
  return new Date(d.getTime() - back * 86400000).toISOString().slice(0, 10);
}
function jyMonth(ts) { return new Date(ts + 8 * 3600000).toISOString().slice(0, 7); }
function jyUniq(list) { var m = {}; list.forEach(function (x) { m[x] = 1; }); return Object.keys(m).length; }

/* o = { taught, hw:{id:doc}, sv:{id:doc}, days:[], tests:[{ts}], wall:[{ts}] } */
function jyScore(o) {
  var hw = Object.keys(o.hw || {}).filter(function (k) { var s = o.hw[k].status; return s === 'submitted' || s === 'graded'; }).length;
  var sv = Object.keys(o.sv || {}).filter(function (k) { return o.sv[k].status === 'submitted'; }).length;
  var n = {
    lesson: Math.max(0, Math.floor(Number(o.taught) || 0)), hw: hw, review: jyUniq(o.days || []),
    test: jyUniq((o.tests || []).map(function (t) { return jyMonth(t.ts); })), sv: sv,
    wall: jyUniq((o.wall || []).map(function (p) { return jyWeek(p.ts); }))
  };
  var total = 0;
  Object.keys(JY_PTS).forEach(function (k) { total += n[k] * JY_PTS[k]; });
  var station = Math.floor(total / JY_STEP);
  return { n: n, total: total, station: station, into: total - station * JY_STEP, left: (station + 1) * JY_STEP - total };
}

/* 里程碑：[種類, 數字]。since = 起始上課日期 YYYY-MM-DD */
function jyBadges(taught, since, today) {
  var out = [];
  [10, 50, 100, 200, 300].forEach(function (n) { if (taught >= n) out.push(['lessons', n]); });
  if (/^\d{4}-\d{2}-\d{2}$/.test(since || '') && today) {
    var m = (+today.slice(0, 4) - +since.slice(0, 4)) * 12 + (+today.slice(5, 7) - +since.slice(5, 7)) - (today.slice(8) < since.slice(8) ? 1 : 0);
    if (m >= 12) out.push(['years', Math.floor(m / 12)]); else if (m >= 6) out.push(['half', 6]);
  }
  return out;
}

/* ───── 寶箱裡的激勵話（拼音由 GoodTeacher 讀音規則現算）。開一個寶箱＝學習力 +1 ───── */
var JY_CHEERS = [
  ['加油，你做得很好！', '¡Ánimo, lo estás haciendo muy bien!', "Keep it up, you're doing great!"],
  ['今天也有進步喔！', '¡Hoy también has avanzado!', 'You made progress today too!'],
  ['慢慢來，比較快。', 'Sin prisa se llega antes.', 'Slow and steady gets there faster.'],
  ['你真的很棒！', '¡Eres genial!', "You're really great!"],
  ['不要怕說錯，多說就會了。', 'No temas equivocarte: hablando se aprende.', "Don't fear mistakes; the more you speak, the better."],
  ['每天一點點，很了不起。', 'Un poquito cada día es admirable.', 'A little every day is amazing.'],
  ['你越來越厲害了！', '¡Cada vez lo haces mejor!', "You're getting better and better!"],
  ['堅持下去，一定可以的！', '¡Sigue así, seguro que puedes!', 'Keep going, you can do it!'],
  ['學中文不簡單，你很勇敢。', 'Aprender chino no es fácil: eres valiente.', "Learning Chinese isn't easy. You're brave."],
  ['一步一步走，就到了。', 'Paso a paso se llega.', "Step by step, you'll get there."],
  ['今天的你比昨天更好。', 'Hoy eres mejor que ayer.', 'You are better today than yesterday.'],
  ['有練習，有差喔！', '¡Se nota que has practicado!', 'Your practice really shows!']
];
function jyCheer(station) { return JY_CHEERS[(Math.max(1, station) - 1) % JY_CHEERS.length]; }
/* 走到了但還沒開的寶箱（從舊到新） */
function jyUnopened(station, opened) {
  var got = {}, out = [], k; (opened || []).forEach(function (n) { got[n] = 1; });
  for (k = 1; k <= station; k++) if (!got[k]) out.push(k);
  return out;
}

/* ───── 寶箱裡的徽章：台灣特色，固定順序，不顯示名稱。第 1–20 站各一個，第 21 站起重來一輪、變金框。
   [代號, 還沒有圖時暫代的表情符號]；圖畫好後放 journey-img/，在 JY_BADGE_IMG 登記 代號: 檔案路徑 ───── */
var JY_BADGES = [
  ['boba', '🧋'], ['bear', '🐻'], ['lantern', '🏮'], ['xiaolongbao', '🥟'], ['slipper', '🩴'], ['taipei101', '🏙️'],
  ['pineapplecake', '🍍'], ['greenman', '🚶'], ['bag', '👜'], ['beefnoodle', '🍜'], ['magpie', '🐦'], ['cooker', '🍲'],
  ['mangoice', '🍧'], ['ubike', '🚲'], ['mooncake', '🥮'], ['luroufan', '🍚'], ['puppet', '🎭'],
  ['chicken', '🍗'], ['receipt', '🧾'], ['banknote', '💵']
];
var JY_BADGE_IMG = {};
JY_BADGES.forEach(function (b) { JY_BADGE_IMG[b[0]] = 'journey-img/badge-' + b[0] + '.webp'; });
/* 第 station 站寶箱裡的徽章 */
function jyBadge(station) {
  var k = Math.max(1, station) - 1;
  return { i: k % JY_BADGES.length, gold: k >= JY_BADGES.length };
}
/* 徽章冊：依開過的寶箱算，每一格 { got, gold } */
function jyAlbum(opened) {
  var out = JY_BADGES.map(function () { return { got: false, gold: false }; });
  (opened || []).forEach(function (n) { var b = jyBadge(n); out[b.i].got = true; if (b.gold) out[b.i].gold = true; });
  return out;
}
function jyBadgeHtml(i, got, gold) {
  var b = JY_BADGES[i], src = JY_BADGE_IMG[b[0]];
  return '<span class="jymedal' + (got ? (src ? ' pic' : '') : ' no') + (gold ? ' gold' : '') + '" data-badge="' + (got ? b[0] : '') + '">' +
    (got ? (src ? '<img src="' + src + '" alt="">' : '<span aria-hidden="true">' + b[1] + '</span>') : '?') + '</span>';
}

/* ───── Q 版人物 ───── */
// 只有兩種造型：g=0 女生（長髮紅衣）、g=1 男生（短髮藍衣）
var JY_LOOKS = [
  { id: 'girl', skin: '#efc39b', hairc: '#4a2f1e', shirt: '#d9695f', long: true },
  { id: 'boy', skin: '#d9a577', hairc: '#20150f', shirt: '#5f7fb0', long: false }
];
// own=true：學生自己選過。舊資料沒有 own，但存的是男生就一定是自己選的（預設是女生）
function jyAvatarClean(a) { var g = a && a.g === 1 ? 1 : 0; return g === 1 || (a && a.own === true) ? { g: g, own: true } : { g: g }; }
/* 實際顯示的基本款：學生選過就用他的，沒選過用老師在後台設的性別（roster 的 jyChar 是 'girl'／'boy'） */
function jyLook(av, chr) { var a = jyAvatarClean(av); return !a.own && (chr === 'girl' || chr === 'boy') ? { g: chr === 'boy' ? 1 : 0 } : a; }
/* 老師指定的 Q 版人物（roster 的 jyChar 欄位），圖是 journey-img/char-代號-姿勢.webp。代號和檔名不放學生名字 */
var JY_CHARS = ['c1', 'c2', 'c3', 'c4', 'c5'];
var JY_POSES = ['front', 'cheer', 'back'];   // 正面微笑、歡呼、背面
function jyCharClean(c) { return JY_CHARS.indexOf(c) >= 0 ? c : ''; }
function jyCharSrc(c, pose) { return 'journey-img/char-' + c + '-' + (JY_POSES.indexOf(pose) >= 0 ? pose : 'front') + '.webp'; }
/* 以腳底中心為 (0,0) 的 SVG 群組。有指定 Q 版人物就用圖，沒有就畫基本款 */
function jyAvatarG(av, pose, chr) {
  var o = '<ellipse cy="2" rx="24" ry="7" fill="#0003"/>';
  if (jyCharClean(chr)) return o + '<image href="' + jyCharSrc(chr, pose) + '" x="-40" y="-112" width="80" height="116" preserveAspectRatio="xMidYMax meet"/>';
  var a = JY_LOOKS[jyAvatarClean(av).g], skin = a.skin, hc = a.hairc, back = pose === 'back';
  var arm = function (d) { return '<path d="' + d + '" fill="none" stroke="' + skin + '" stroke-width="8" stroke-linecap="round"/>'; };
  if (a.long && !back) o += '<path d="M-31-62Q-36-100 0-100Q36-100 31-62L33-26Q0-16-33-26Z" fill="' + hc + '"/>';
  o += '<rect x="-13" y="-14" width="10" height="16" rx="4" fill="' + skin + '"/><rect x="3" y="-14" width="10" height="16" rx="4" fill="' + skin + '"/>';
  if (pose === 'cheer') o += arm('M-14-32L-34-56') + arm('M14-32L34-56');
  o += '<rect x="-18" y="-40" width="36" height="30" rx="12" fill="' + a.shirt + '"/><circle cy="-66" r="28" fill="' + skin + '"/>';
  if (back) return o + (a.long ? '<path d="M-31-62Q-36-100 0-100Q36-100 31-62L30-38Q0-28-30-38Z" fill="' + hc + '"/>'
    : '<path d="M-29-66Q-30-98 0-97Q30-98 29-66Q28-48 14-45L-14-45Q-28-48-29-66Z" fill="' + hc + '"/>');
  o += '<path d="M-29-64Q-32-98 0-96Q32-98 29-64Q18-82 4-84Q-10-70-29-64Z" fill="' + hc + '"/>' +
    '<circle cx="-10" cy="-62" r="3.6" fill="#2b221c"/><circle cx="10" cy="-62" r="3.6" fill="#2b221c"/>';
  return o + (pose === 'cheer' ? '<path d="M-8-52Q0-38 8-52Z" fill="#2b221c"/>' : '<path d="M-6-51Q0-45 6-51" stroke="#2b221c" stroke-width="2.4" fill="none" stroke-linecap="round"/>');
}
function jyAvatarSvg(av, h, pose, chr) { return '<svg class="jyav" viewBox="-40 -118 80 128" height="' + h + '" aria-hidden="true">' + jyAvatarG(av, pose, chr) + '</svg>'; }
/* 沿折線 pts=[[x,y],…] 走了 t（0–1）時的位置 */
function jyAlong(pts, t) {
  var len = [], sum = 0, i;
  for (i = 1; i < pts.length; i++) { len.push(Math.hypot(pts[i][0] - pts[i - 1][0], pts[i][1] - pts[i - 1][1])); sum += len[i - 1]; }
  var left = Math.max(0, Math.min(1, t)) * sum;
  for (i = 0; i < len.length; i++) {
    if (left <= len[i] && len[i]) { var f = left / len[i]; return [pts[i][0] + (pts[i + 1][0] - pts[i][0]) * f, pts[i][1] + (pts[i + 1][1] - pts[i][1]) * f]; }
    left -= len[i];
  }
  return pts[pts.length - 1].slice();
}

/* ───── 地圖 ───── */
var JY_GAP = 170, JY_W = 390;
var JY_SCENES = [   // [招牌, 牆, 側面, 屋頂]；地點和物品交錯，走完一輪重來
  ['夜市', '#f2d58a', '#d3b064', '#d9764a'], ['珍珠奶茶', '#f2d58a', '#d3b064', '#d9764a'], ['早餐店', '#f6e3b4', '#dcc48c', '#6f8f72'],
  ['台北101', '#cfe3da', '#a5c6b9', '#4f8a78'], ['台灣黑熊', '#f2d58a', '#d3b064', '#d9764a'], ['手搖飲', '#cfe0e8', '#a9c2ce', '#7d8fb3'],
  ['麵店', '#f2d58a', '#d3b064', '#d9764a'], ['總統府', '#e7b7a4', '#c9907c', '#a45a47'], ['藍白拖', '#f2d58a', '#d3b064', '#d9764a'],
  ['便利商店', '#eef0ea', '#cdd3c8', '#5f9a8c'], ['紅綠燈', '#f2d58a', '#d3b064', '#d9764a'], ['捷運站', '#e3e6ea', '#bfc6cd', '#4f78a8'],
  ['廟', '#e8c9a0', '#c9a276', '#c4553f'], ['機車行', '#f2d58a', '#d3b064', '#d9764a'],
  ['中正紀念堂', '#f4f1e8', '#d6d1c2', '#3f5f9a'], ['茄芷袋', '#f2d58a', '#d3b064', '#d9764a'], ['傳統市場', '#e9d5c4', '#cbb09b', '#8b6fa8']
];
var jyX = function (k) { return k % 2 ? 275 : 115; };
function jyHouse(x, y, s) {
  return '<g transform="translate(' + x + ',' + y + ')"><ellipse cx="4" cy="3" rx="60" ry="10" fill="#0002"/><path d="M-42 0V-48H28V0Z" fill="' + s[1] + '"/><path d="M28 0V-48L48-60V-12Z" fill="' + s[2] + '"/>' +
    '<path d="M-50-46L-28-76H44L34-46Z" fill="' + s[3] + '"/><path d="M34-46L44-76L56-58Z" fill="' + s[2] + '"/><rect x="-16" y="-27" width="18" height="27" rx="3" fill="#7a4a36"/>' +
    '</g>';
}
/* 底部中心放在 (x, y)；在路右邊時左右翻面，讓店面朝著路 */
function jyPic(src, x, y, w, h, flip) {
  return '<g transform="translate(' + x + ',' + y + ')' + (flip ? ' scale(-1,1)' : '') + '"><image href="' + src + '" x="' + (-w / 2) + '" y="' + (-h) + '" width="' + w + '" height="' + h + '"/></g>';
}
function jyTree(x, y) { return '<g transform="translate(' + x + ',' + y + ')"><ellipse rx="16" ry="5" fill="#0002"/><rect x="-4" y="-16" width="8" height="16" fill="#8a5a3a"/><circle cy="-29" r="18" fill="#6f9b63"/><circle cx="-6" cy="-35" r="8" fill="#83ae75"/></g>'; }
function jyChest(x, y, open) {
  return '<g transform="translate(' + x + ',' + y + ')"><image href="' + (open ? 'journey-img/chest-open.webp' : 'journey-img/chest.webp') + '" x="-27" y="-40" width="54" height="44"/></g>';
}
/* o = { score, from（上次看到的總分）, avatar, chr, name, goal, opened:[開過的站號] }。回傳 SVG；人物外面包 id="jyMe"，寶箱帶 data-chest="站號"（只有到過的能按）；沒開的會發亮，開過的是打開的樣子 */
function jyMapSvg(o) {
  var sc = o.score, st = sc.station, lo = Math.max(0, st - 8), hi = st + 3, H = (hi - lo) * JY_GAP + 230;
  var esc = function (s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); };
  var Y = function (k) { return H - 60 - (k - lo) * JY_GAP; };
  var s = '<svg class="jymap" viewBox="0 0 ' + JY_W + ' ' + H + '" width="100%" xmlns="http://www.w3.org/2000/svg"><rect width="' + JY_W + '" height="' + H + '" fill="#d9e4bd"/>';
  var k, d = 'M' + jyX(lo) + ' ' + Y(lo);
  for (k = lo + 1; k <= hi; k++) d += 'L' + jyX(k) + ' ' + Y(k);
  [['#b9805a', 44, 9], ['#e2b48a', 44, 0], ['#f3d3ae', 30, -1]].forEach(function (p) {
    s += '<path d="' + d + '" transform="translate(0,' + p[2] + ')" fill="none" stroke="' + p[0] + '" stroke-width="' + p[1] + '" stroke-linejoin="round" stroke-linecap="round"/>';
  });
  for (k = lo; k <= hi; k++) {   // 房子放在路的另一側
    var right = !(k % 2), sx = right ? 325 : 62, sy = Y(k) - 8, scn = JY_SCENES[k % JY_SCENES.length], pic = JY_IMG[scn[0]];
    if (pic) s += jyPic(pic[0], sx, sy + 4, pic[1], pic[2], right) + jyPic(pic[3], right ? 48 : 342, sy + 14, pic[4], pic[5], false);
    else s += jyHouse(sx, sy, scn) + jyTree(right ? 40 : 352, Y(k) - 70);
  }
  var got = {}; (o.opened || []).forEach(function (n) { got[n] = 1; });
  for (k = Math.max(1, lo); k <= hi; k++) {
    var reached = k <= st, ready = reached && !got[k];
    s += '<g ' + (reached ? 'data-chest="' + k + '" data-state="' + (ready ? 'ready' : 'open') + '" role="button" tabindex="0" style="cursor:pointer"' : '') + '>' +
      (ready ? '<circle cx="' + jyX(k) + '" cy="' + (Y(k) - 14) + '" r="31" fill="#ffd34d" opacity=".45"><animate attributeName="opacity" values=".15;.65;.15" dur="1.6s" repeatCount="indefinite"/></circle>' : '') +
      jyChest(jyX(k), Y(k), reached && !ready) + '</g>';
  }
  // 人物在本站和下一站中間，依分數比例；剛到站時站在寶箱旁邊一點
  var at = function (total) {
    var k = Math.floor(total / JY_STEP), f = 0.12 + 0.76 * ((total - k * JY_STEP) / JY_STEP);
    return [+(jyX(k) + (jyX(k + 1) - jyX(k)) * f).toFixed(1), +(Y(k) - JY_GAP * f).toFixed(1)];
  };
  var end = at(sc.total), walk = null;
  // 分數比上次看到的多，才從那時的位置走過來（最多從兩站前開始，起點才看得到）
  if (typeof o.from === 'number' && o.from >= 0 && o.from < sc.total) {
    var from = Math.max(o.from, sc.total - 2 * JY_STEP);
    walk = [at(from)];
    for (k = Math.floor(from / JY_STEP) + 1; k <= st; k++) walk.push([jyX(k), Y(k)]);
    walk.push(end);
  }
  var nm = String(o.name || '').slice(0, 14);
  s += '<g id="jyMe" transform="translate(' + end[0] + ',' + end[1] + ')"' + (walk ? ' data-walk="' + JSON.stringify(walk) + '"' : '') + '>' +
    '<g class="jyfront">' + jyAvatarG(o.avatar, 'front', o.chr) + '</g><g class="jyback" style="display:none">' + jyAvatarG(o.avatar, 'back', o.chr) + '</g>' +
    (nm ? '<rect x="-40" y="7" width="80" height="18" rx="9" fill="#fff"/><text y="20" font-size="11" text-anchor="middle" fill="#3b372f">' + esc(nm) + '</text>' : '') + '</g>';
  return s + '</svg>';
}

/* ───── 介面文字 ───── */
var JY_I18N = {
  es: { album: 'Mis insignias', power: 'Poder de estudio', chestsLeft: 'Cofres sin abrir: {n}', plus: 'Poder de estudio +1', title: 'Mi camino', open: 'Ver', back: '‹ Volver', station: 'Parada {n}', left: 'Te faltan {n} puntos para la parada {k}', pts: '{n} puntos', goal: 'Meta', me: 'Mi personaje', done: 'Listo', save: 'Guardando…', saveErr: 'No se pudo guardar',
    girl: 'Chica', boy: 'Chico', how: '¿Cómo ganar puntos?', close: 'Cerrar', badges: 'Logros', lessons: '{n} clases', half: 'Medio año aprendiendo', years: '{n} año(s) aprendiendo',
    lesson: 'Una clase', hw: 'Entregar una tarea', review: 'Repasar {m} tarjetas (1 vez al día)', test: 'Hacer la prueba de nivel (1 vez al mes)', sv: 'Responder una encuesta', wall: 'Escribir en el muro (1 vez a la semana)' },
  en: { album: 'My badges', power: 'Study power', chestsLeft: 'Chests to open: {n}', plus: 'Study power +1', title: 'My journey', open: 'Open', back: '‹ Back', station: 'Stop {n}', left: '{n} points to stop {k}', pts: '{n} points', goal: 'Goal', me: 'My character', done: 'Done', save: 'Saving…', saveErr: 'Could not save',
    girl: 'Girl', boy: 'Boy', how: 'How to earn points', close: 'Close', badges: 'Milestones', lessons: '{n} classes', half: 'Half a year of Chinese', years: '{n} year(s) of Chinese',
    lesson: 'Take a class', hw: 'Hand in homework', review: 'Review {m} cards (once a day)', test: 'Take the level test (once a month)', sv: 'Answer a survey', wall: 'Post on the wall (once a week)' },
  tc: { album: '徽章冊', power: '學習力', chestsLeft: '還有 {n} 個寶箱沒開', plus: '學習力 +1', title: '我的旅程', open: '打開', back: '‹ 返回', station: '第 {n} 站', left: '再 {n} 分就到第 {k} 站', pts: '{n} 分', goal: '目標', me: '我的人物', done: '完成', save: '儲存中…', saveErr: '沒有存成功',
    girl: '女生', boy: '男生', how: '怎麼拿分？', close: '關閉', badges: '里程碑', lessons: '上課 {n} 堂', half: '學中文半年', years: '學中文 {n} 年',
    lesson: '上一堂課', hw: '交一份作業', review: '複習 {m} 張單字卡（一天一次）', test: '做能力測驗（一個月一次）', sv: '填一份問卷', wall: '在留言板留言（一週一次）' },
  sc: { album: '徽章册', power: '学习力', chestsLeft: '还有 {n} 个宝箱没开', plus: '学习力 +1', title: '我的旅程', open: '打开', back: '‹ 返回', station: '第 {n} 站', left: '再 {n} 分就到第 {k} 站', pts: '{n} 分', goal: '目标', me: '我的人物', done: '完成', save: '储存中…', saveErr: '没有存成功',
    girl: '女生', boy: '男生', how: '怎么拿分？', close: '关闭', badges: '里程碑', lessons: '上课 {n} 堂', half: '学中文半年', years: '学中文 {n} 年',
    lesson: '上一堂课', hw: '交一份作业', review: '复习 {m} 张单字卡（一天一次）', test: '做能力测验（一个月一次）', sv: '填一份问卷', wall: '在留言板留言（一周一次）' }
};
function jyT(lang, k, p) {
  var s = (JY_I18N[lang] || JY_I18N.es)[k];
  if (s === undefined) s = JY_I18N.es[k];
  return String(s).replace(/\{(\w+)\}/g, function (_, x) { return p && p[x] !== undefined ? p[x] : ''; });
}
