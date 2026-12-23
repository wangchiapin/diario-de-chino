/* =====================================================================
   Diario de chino · 「單字卡」（老師後台：從一位學生的單字抽 3 個，做成圖片用 WhatsApp 傳給他）
   不寫任何 Firestore 資料。抽過的字記在這台電腦的瀏覽器（localStorage）。
   前半是純計算（tests/run.js 會測），後半是小視窗和畫圖。
===================================================================== */
var CARD_SIGN = '@cadadiaunosminutos_ben_chino';
var CARD_TEXT = { es: { title: 'Repaso de hoy', locale: 'es-ES' }, en: { title: "Today's review", locale: 'en-US' } };

/* 單字池：單字總表 (totals) ＋ 課後摘要的單字，同一個字合併；老師隱藏的字 (hide) 不放 */
function cardPool(totals, sums, hide) {
  var W = {}, out = [], H = {};
  (hide || []).forEach(function (z) { H[z] = 1; });
  function add(v) {
    var zh = String((v && v.zh) || '').trim(); if (!zh || H[zh]) return;
    var x = W['$' + zh];
    if (!x) { x = W['$' + zh] = { zh: zh, py: '', es: '', en: '' }; out.push(x); }
    ['py', 'es', 'en'].forEach(function (k) { if (!x[k] && v[k]) x[k] = String(v[k]).trim(); });
  }
  (totals || []).forEach(add);
  (sums || []).forEach(function (s) { (s.vocab || []).forEach(add); });
  return out;
}
/* 抽 n 個：沒抽過的優先；不夠時，從最久以前抽過的補。hist = 抽過的字（舊→新）；skip = 這次不要的字 */
function cardPick(pool, hist, n, skip, rnd) {
  rnd = rnd || Math.random;
  var H = hist || [], S = {};
  (skip || []).forEach(function (z) { S[z] = 1; });
  var can = pool.filter(function (w) { return !S[w.zh]; });
  var fresh = can.filter(function (w) { return H.indexOf(w.zh) < 0; });
  for (var i = fresh.length - 1; i > 0; i--) { var j = Math.floor(rnd() * (i + 1)), t = fresh[i]; fresh[i] = fresh[j]; fresh[j] = t; }
  var old = can.filter(function (w) { return H.indexOf(w.zh) > -1; }).sort(function (a, b) { return H.indexOf(a.zh) - H.indexOf(b.zh); });
  return fresh.concat(old).slice(0, n);
}
function cardRemember(hist, words) {
  return (hist || []).filter(function (z) { return words.indexOf(z) < 0; }).concat(words).slice(-500);
}
/* 上課例句裡含有這個字的句子（不重複） */
function cardExamples(sums, zh) {
  var seen = {}, out = [];
  (sums || []).forEach(function (s) {
    (s.points || []).forEach(function (p) {
      (p.ex || []).forEach(function (e) { if (e.zh && e.zh.indexOf(zh) > -1 && !seen['$' + e.zh]) { seen['$' + e.zh] = 1; out.push(e); } });
    });
  });
  return out;
}
function cardMean(x, lang) { return lang === 'en' ? (x.en || x.es || '') : (x.es || x.en || ''); }

/* ───────── 小視窗 ───────── */
var cardBox = null;
function cardClose() { if (cardBox) { cardBox.remove(); cardBox = null; } }

/* o = { sid, name, lang:'es'|'en', script:'sc'|'tc', phone, pool, sums, ua, touch } */
function cardOpen(o) {
  cardClose();
  var key = 'dc.card.' + o.sid;
  function hist() { try { var h = JSON.parse(localStorage.getItem(key)); return Array.isArray(h) ? h : []; } catch (e) { return []; } }
  function pinyin(zh) { try { return String(ptWord(zh) || '').replace(/\s*[。，、！？；：．,.!?;:「」『』（）()"]+/g, '').replace(/\s+/g, ' ').trim(); } catch (e) { return ''; } }
  var toSc = null;
  function show(zh) {
    if (script !== 'sc' || typeof OpenCC === 'undefined') return zh;
    if (!toSc) toSc = OpenCC.Converter({ from: 'tw', to: 'cn' });
    return toSc(zh);
  }
  var lang = o.lang === 'en' ? 'en' : 'es', script = o.script === 'tc' ? 'tc' : 'sc';

  function item(w) {
    var it = { w: w, py: w.py || pinyin(w.zh), tr: cardMean(w, lang), ex: cardExamples(o.sums, w.zh), mode: 'none', ei: 0, own: { zh: '', py: '', tr: '', pyTouched: false } };
    return it;
  }
  var items = cardPick(o.pool, hist(), 3).map(item);

  var el = function (tag, cls, text) { var x = document.createElement(tag); if (cls) x.className = cls; if (text != null) x.textContent = text; return x; };
  var box = cardBox = el('div'); box.id = 'cardBox';
  var panel = el('div', 'cardPanel'); box.appendChild(panel);
  var head = el('div', 'row'); head.appendChild(el('h2', '', o.name + ' 的單字卡'));
  var x = el('button', 'tiny quiet', '關閉'); x.id = 'cardX'; x.onclick = cardClose; head.appendChild(x); panel.appendChild(head);
  if (!items.length) { panel.appendChild(el('div', 'muted', '這位學生還沒有單字。派過有單字的作業、發過課後摘要，或在「單字」分頁加字之後就能用。')); document.body.appendChild(box); return; }
  var cols = el('div', 'cardCols'); panel.appendChild(cols);
  var form = el('div'), side = el('div', 'cardSide'); cols.appendChild(form); cols.appendChild(side);
  var opts = el('div', 'row small'); form.appendChild(opts);
  function sel(id, list, val, on) {
    var s = el('select'); s.id = id;
    list.forEach(function (p) { var op = el('option', '', p[1]); op.value = p[0]; s.appendChild(op); });
    s.value = val; s.onchange = function () { on(s.value); }; return s;
  }
  opts.appendChild(el('span', '', '圖片語言'));
  opts.appendChild(sel('cardLang', [['es', '西文'], ['en', 'English']], lang, function (v) {
    lang = v; items.forEach(function (it) { it.tr = cardMean(it.w, lang); }); rows(); draw();
  }));
  opts.appendChild(el('span', '', '中文字'));
  opts.appendChild(sel('cardScript', [['sc', '簡體'], ['tc', '繁體']], script, function (v) { script = v; rows(); draw(); }));
  var list = el('div'); form.appendChild(list);
  var cv = document.createElement('canvas'); cv.id = 'cardCv'; side.appendChild(cv);
  var acts = el('div', 'row'); side.appendChild(acts);
  var go = el('button', '', o.phone ? '複製圖片並開 WhatsApp' : '複製圖片'); go.id = 'cardGo'; acts.appendChild(go);
  var dl = el('button', 'quiet', '下載圖片'); dl.id = 'cardDl'; acts.appendChild(dl);
  var msg = el('div', 'small'); msg.id = 'cardMsg'; side.appendChild(msg);
  if (!o.phone) msg.textContent = '還沒填這位學生的 WhatsApp 號碼，只能複製或下載。';

  function input(cls, val, ph, on) {
    var i = el('input', cls); i.value = val; i.placeholder = ph;
    i.oninput = function () { on(i.value); draw(); }; return i;
  }
  function rows() {
    list.textContent = '';
    items.forEach(function (it, n) {
      var r = el('div', 'hwrow cardItem'); list.appendChild(r);
      var top = el('div', 'row'); r.appendChild(top);
      top.appendChild(el('b', 'cardZh', show(it.w.zh)));
      var sw = el('button', 'tiny quiet cardSwap', '換一個');
      var used = items.map(function (y) { return y.w.zh; });
      sw.disabled = o.pool.length <= items.length;
      sw.onclick = function () { var w = cardPick(o.pool, hist(), 1, used)[0]; if (w) { items[n] = item(w); rows(); draw(); } };
      top.appendChild(sw);
      var g = el('div', 'cardPair'); r.appendChild(g);
      g.appendChild(input('cardPy', it.py, '拼音', function (v) { it.py = v; }));
      g.appendChild(input('cardTr', it.tr, '翻譯', function (v) { it.tr = v; }));
      var modes = [['none', '不要例句']];
      it.ex.forEach(function (e, k) { modes.push(['ex' + k, '上課例句：' + show(e.zh)]); });
      modes.push(['own', '自己打']);
      r.appendChild(sel('', modes, it.mode === 'ex' ? 'ex' + it.ei : it.mode, function (v) {
        if (v.indexOf('ex') === 0) { it.mode = 'ex'; it.ei = +v.slice(2); } else it.mode = v;
        rows(); draw();
      }));
      r.lastChild.className = 'cardMode';
      if (it.mode === 'own') {
        var py;
        r.appendChild(input('cardOwnZh', it.own.zh, '中文句子', function (v) { it.own.zh = v; if (!it.own.pyTouched) { it.own.py = pinyin(v); py.value = it.own.py; } }));
        py = input('cardOwnPy', it.own.py, '句子拼音（自動產生，可以改）', function (v) { it.own.py = v; it.own.pyTouched = !!v; });
        r.appendChild(py);
        r.appendChild(input('cardOwnTr', it.own.tr, '句子翻譯', function (v) { it.own.tr = v; }));
      }
    });
  }
  function data() {
    return {
      title: CARD_TEXT[lang].title,
      sub: o.name + ' · ' + new Date().toLocaleDateString(CARD_TEXT[lang].locale, { timeZone: 'Asia/Taipei', year: 'numeric', month: 'long', day: 'numeric' }),
      sign: CARD_SIGN, sc: script === 'sc',
      cards: items.map(function (it) {
        var e = it.mode === 'ex' ? it.ex[it.ei] : null, ex = null;
        if (e) ex = { zh: show(e.zh), py: pinyin(e.zh), tr: cardMean(e, lang) };
        else if (it.mode === 'own' && it.own.zh.trim()) ex = { zh: it.own.zh.trim(), py: it.own.py.trim(), tr: it.own.tr.trim() };
        return { zh: show(it.w.zh), py: it.py.trim(), tr: it.tr.trim(), ex: ex };
      })
    };
  }
  function draw() { cardDraw(cv, data()); }
  function used() { try { localStorage.setItem(key, JSON.stringify(cardRemember(hist(), items.map(function (it) { return it.w.zh; })))); } catch (e) {} }
  function say(t, bad) { msg.textContent = t; msg.className = 'small ' + (bad ? 'err' : 'ok'); }
  function blob() { return new Promise(function (res) { cv.toBlob(res, 'image/png'); }); }
  go.onclick = function () {
    var done;
    try { done = navigator.clipboard.write([new ClipboardItem({ 'image/png': blob() })]); } catch (e) { done = Promise.reject(e); }
    done.then(function () {
      used();
      if (!o.phone) return say('✓ 圖片已複製，貼到聊天室按 Ctrl+V');
      var url = ntWaUrl(o.phone, '', o.ua, o.touch);
      if (!window.open(url, 'dc_wa')) {
        say('✓ 圖片已複製。瀏覽器擋住了新分頁，請點：');
        var a = el('a', '', '開啟 WhatsApp'); a.href = url; a.target = '_blank'; a.rel = 'noopener'; msg.appendChild(a);
        return;
      }
      say('✓ 圖片已複製。到 WhatsApp 聊天室按 Ctrl+V，再送出');
    }, function (e) { console.error(e); say('沒辦法複製圖片，請改按「下載圖片」', true); });
  };
  dl.onclick = function () {
    blob().then(function (b) {
      var a = el('a'); a.href = URL.createObjectURL(b); a.download = 'repaso ' + o.name.replace(/[^\p{L}\p{N} ._-]/gu, '') + '.png';
      document.body.appendChild(a); a.click(); a.remove(); setTimeout(function () { URL.revokeObjectURL(a.href); }, 2000);
      used(); say('✓ 已下載');
    });
  };
  document.body.appendChild(box);
  rows(); draw();
}

/* ───────── 畫圖（寬 1080，高度看內容） ───────── */
function cardWrap(g, text, max) {
  var out = [], line = '';
  String(text).split(/(\s+|[\u3000-\u9fff\uff00-\uffef])/).filter(Boolean).forEach(function (tok) {
    if (g.measureText(line + tok).width <= max) { line += tok; return; }
    if (/^[，。、！？；：）」』]$/.test(tok)) { line += tok; return; }   // 標點不放行首
    if (line.trim()) out.push(line.trim());
    line = /^\s+$/.test(tok) ? '' : tok;
    while (g.measureText(line).width > max && line.length > 1) {   // 一個超長的詞：硬切
      var k = line.length - 1; while (k > 1 && g.measureText(line.slice(0, k)).width > max) k--;
      out.push(line.slice(0, k)); line = line.slice(k);
    }
  });
  if (line.trim()) out.push(line.trim());
  return out;
}
function cardDraw(cv, d) {
  var W = 1080, g = cv.getContext('2d');
  var zhFont = d.sc ? '"Microsoft YaHei","PingFang SC","Noto Sans CJK SC"' : '"Microsoft JhengHei","PingFang TC","Noto Sans CJK TC"';
  var latin = '"Segoe UI",Inter,system-ui,';
  function paint(real) {
    function text(t, x, y, size, color, bold, max, lh, right) {
      if (!t) return 0;
      g.font = (bold ? '700 ' : '400 ') + size + 'px ' + latin + zhFont + ',sans-serif';
      var lines = cardWrap(g, t, max), step = Math.round(size * (lh || 1.4));
      if (real) { g.fillStyle = color; g.textAlign = right ? 'right' : 'left'; g.textBaseline = 'middle'; lines.forEach(function (l, i) { g.fillText(l, x, y + step * i + step / 2); }); }
      return lines.length * step;
    }
    function box(y, h) {
      if (!real) return;
      g.fillStyle = '#fffdf9'; g.strokeStyle = '#ddd8cc'; g.lineWidth = 2;
      g.beginPath(); g.roundRect(72, y, W - 144, h, 22); g.fill(); g.stroke();
    }
    var y = 70;
    y += text(d.title, 72, y, 52, '#33332f', true, W - 144, 1.3);
    y += text(d.sub, 72, y, 28, '#7a776e', false, W - 144) + 30;
    var x = 114, max = W - 228;
    d.cards.forEach(function (c, i) {
      function inside(yy) {
        var t = yy + 28;
        t += text(c.zh, x, t, 76, '#33332f', true, max, 1.25);
        t += text(c.py, x, t, 32, '#5f7a5c', false, max);
        t += text(c.tr, x, t, 32, '#55534c', false, max);
        if (c.ex) {
          t += 18;
          if (real) { g.strokeStyle = '#e6e1d6'; g.lineWidth = 2; g.beginPath(); g.moveTo(x, t); g.lineTo(W - x, t); g.stroke(); }
          t += 14;
          t += text(c.ex.zh, x, t, 36, '#33332f', false, max, 1.45);
          t += text(c.ex.py, x, t, 24, '#5f7a5c', false, max);
          t += text(c.ex.tr, x, t, 25, '#77746b', false, max);
        }
        return t + 28 - yy;
      }
      var keep = real; real = false; var h = inside(y); real = keep;
      box(y, h); inside(y);
      y += h + 26;
    });
    y += text(d.sign, W - 72, y + 6, 26, '#8d897e', false, W - 144, 1.4, true) + 56;
    return y;
  }
  var H = paint(false);
  cv.width = W; cv.height = H;
  g.fillStyle = '#f4f1ea'; g.fillRect(0, 0, W, H);
  paint(true);
}
