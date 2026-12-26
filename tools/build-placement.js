/* 從 tools/placement-src.js 產生 placement-bank.js：補簡體（OpenCC）和拼音（GoodTeacher 讀音，和網站同一套 portal-pinyin.js）。
   用法：npm i --no-save pinyin-pro@3.29.5（裝在別的資料夾也可以，用 NODE_PATH 指過去）→ node tools/build-placement.js */
const fs = require('fs'), path = require('path'), vm = require('vm');
const root = path.join(__dirname, '..'), SRC = require('./placement-src.js');
const read = f => fs.readFileSync(path.join(root, f), 'utf8');
const ctx = vm.createContext({ console, Map, pinyinPro: require('pinyin-pro'), fetch: () => Promise.resolve({ ok: true, json: () => JSON.parse(read('gt-readings.json')) }) });
ctx.window = ctx; ctx.globalThis = ctx;
vm.runInContext(read('vendor/opencc-t2cn.js') + ';\n' + read('portal-pinyin.js') + ';this.__syl = syllables; this.__gt = gtLoad;', ctx);
const conv = ctx.OpenCC.Converter({ from: 'tw', to: 'cn' });
const S = t => conv(t).replace(/姊/g, '姐');
const two = x => { const p = x.split('|'); if (p.length !== 2) throw new Error('缺英文：' + x); return { e: p[0], n: p[1] }; };
const PN = '，。？！、：；「」';
function py(t) { return ctx.__syl(t).map(x => x.isZh ? x.py : x.ch).join(' ').replace(/(＿ ?)+/g, '＿＿ ').replace(/ +/g, ' ').trim(); }
/* 片段放回整句裡標音，再切出來（多音字才會對） */
function pyIn(full, at, len) { return ctx.__syl(full).slice(at, at + len).map(x => x.isZh ? x.py : x.ch).join(' ').trim(); }
/* 選項裡的「得」一律標 de：不然錯的句子會標成 dé，看拼音就猜得出答案 */
const neu = (t, p) => { const c = [...t], a = p.split(' '); return c.length === a.length ? a.map((x, i) => c[i] === '得' ? 'de' : x).join(' ') : p; };
const opt = t => zh(t, neu(t, py(t)));
const zh = (t, p) => ({ s: S(t), t: t, p: p || py(t) });
ctx.__gt().then(() => {
  const items = [], pass = {};
  for (let lv = 1; lv <= 6; lv++) {
    const L = SRC[lv], id = (k, i) => k + lv + '.' + (i + 1);
    L.V.forEach((r, i) => items.push({ id: id('v', i), lv, k: 'v', q: zh(r[0]), o: r.slice(1).map(two) }));
    let n = 0;
    const gap = (r, k, i, f0) => {
      const at = r[0].indexOf('＿＿'), full = w => r[0].replace('＿＿', w), a = r[1], f = full(a);
      const p = [pyIn(f, 0, at), '＿＿', pyIn(f, at + a.length, f.length)].join(' ').trim();
      items.push(Object.assign({ id: id(k, i), lv, k }, f0 ? { f: f0 } : {}, { q: zh(r[0], p), o: r.slice(1).map(opt) }));
    };
    (L.W || []).forEach((r, i) => gap(r, 'v', L.V.length + i, 'w'));
    L.G.forEach(r => gap(r, 'g', n++));
    (L.C || []).forEach(r => items.push({ id: id('g', n++), lv, k: 'g', f: 'c', o: r.map(opt) }));
    (L.O || []).forEach(r => {
      let at = 0; const w = r[1].slice(), full = r[2][0];
      const left = w.map((c, i) => i), chips = [];   // 照第一個答案的順序切，標出每塊的拼音
      while (at < full.length) {
        const k = left.filter(i => full.startsWith(w[i], at)).sort((a, b) => w[b].length - w[a].length)[0];
        if (k == null) throw new Error('排不出來：' + full);
        left.splice(left.indexOf(k), 1); chips.push(zh(w[k], pyIn(full, at, w[k].length))); at += w[k].length;
      }
      if (left.length) throw new Error('詞塊沒用完：' + full);
      items.push({ id: id('g', n++), lv, k: 'g', f: 'o', q: two(r[0]), w: chips, a: r[2] });
    });
    L.R.forEach((r, i) => {
      const pid = 'p' + lv + '.' + (i + 1); pass[pid] = Object.assign({ lv }, zh(r.t));
      r.q.forEach((q, j) => items.push({ id: 'r' + lv + '.' + (i * 2 + j + 1), lv, k: 'r', p: pid, q: two(q[0]), o: q.slice(1).map(two) }));
    });
  }
  fs.writeFileSync(path.join(root, 'placement-bank.js'), '/* 能力分級測驗題庫（Pre-A1–C1）。由 tools/build-placement.js 從 tools/placement-src.js 產生，不要直接改這份。\n   lv 1–6＝八千詞的準備、入門、基礎、進階、高階、流利；k：v 單字、g 語法、r 閱讀；f：w 選詞填空（單字題）、c 選正確的句子、o 排句子（w 詞塊、a 所有正確排法）。\n   有 o 的題目，第一個選項是正確答案（程式會打亂）。s 簡體、t 繁體、p 拼音（GoodTeacher 讀音）、e 西文、n 英文。 */\nwindow.PLACEMENT_BANK=' + JSON.stringify({ items, pass }) + ';\n');
  console.log(items.length + ' 題');
});
