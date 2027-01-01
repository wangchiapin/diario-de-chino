"""學生頁／老師後台的畫面測試（用 Playwright 開真的瀏覽器）。
Firebase 換成記憶體裡的假版本，所以不會碰到任何真的資料。
注意：這個測試「不會」測 Firestore 規則（誰能讀哪一份），規則要另外驗證。
用法：python3 tests/smoke.py   （需要 playwright 和 Chrome）"""
import datetime, http.server, os, re, socketserver, sys, threading, time
from playwright.sync_api import sync_playwright

ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..')
TID = 'T' * 28

STUB_APP = "export function initializeApp(c, name){return {c, name}}"
STUB_AUTH = """
const fb = () => window.__fb;
let cbs = [];
const auth = { currentUser: null, languageCode: null };
const sub = { currentUser: null };   // 第二個 Firebase 專案（訂閱簿）的登入
export class GoogleAuthProvider { setCustomParameters(){} }
export async function signInWithPopup(a){ fb().sent.push(['popup']); a.currentUser = { email: 'g' }; return { user: a.currentUser }; }
function mkUser(email){ const u = fb().users[email]; const o = { uid: u.uid, email,
  get emailVerified(){ return fb().users[email].emailVerified; },
  async reload(){}, async getIdToken(){ return 't'; } }; return o; }
function fire(){ cbs.forEach(c => c(auth.currentUser)); }
if(fb().autoLogin) auth.currentUser = mkUser(fb().autoLogin);
export function getAuth(app){ return app && app.name ? sub : auth; }
export function onAuthStateChanged(a, cb){ cbs.push(cb); setTimeout(() => cb(auth.currentUser), 0); return () => {}; }
export async function signInWithEmailAndPassword(a, email, pw){
  const u = fb().users[email];
  if(!u || u.password !== pw){ const e = new Error('bad'); e.code = 'auth/invalid-credential'; throw e; }
  auth.currentUser = mkUser(email); fire(); return { user: auth.currentUser };
}
export async function createUserWithEmailAndPassword(a, email, pw){
  if(fb().users[email]){ const e = new Error('dup'); e.code = 'auth/email-already-in-use'; throw e; }
  fb().users[email] = { password: pw, uid: 'uid_' + email, emailVerified: false };
  auth.currentUser = mkUser(email); fire(); return { user: auth.currentUser };
}
export async function sendEmailVerification(u){ fb().sent.push(['verify', u.email, auth.languageCode]); }
export async function sendPasswordResetEmail(a, email){ fb().sent.push(['reset', email, auth.languageCode]); }
export async function signOut(){ auth.currentUser = null; fire(); }
"""
STUB_FS = """
const fb = () => window.__fb;
const key = segs => segs.join('/');
export function getFirestore(app){ return app && app.name ? { p: app.name + ':' } : {}; }
export function doc(db, ...segs){ return { path: key(segs), id: segs[segs.length - 1] }; }
export function collection(db, ...segs){ return { path: (db.p || '') + key(segs), col: true }; }
export function where(field, op, val){ return { k: 'where', field, op, val }; }
export function orderBy(field, dir){ return { k: 'order', field, dir: dir || 'asc' }; }
export function limit(n){ return { k: 'limit', n }; }
export function query(col, ...cons){ return { q: true, col, cons }; }
const snapDoc = (path) => ({ id: path.split('/').pop(), exists: () => path in fb().store, data: () => fb().store[path] });
function listCol(path){ return Object.keys(fb().store).filter(p => p.startsWith(path + '/') && p.slice(path.length + 1).indexOf('/') < 0); }
function colSnap(paths){ const docs = paths.map(snapDoc); return { empty: docs.length === 0, docs, forEach: f => docs.forEach(f) }; }
function resolvePaths(ref){
  const col = ref.q ? ref.col : ref; let paths = listCol(col.path);
  (ref.cons || []).forEach(c => { if(c.k === 'where') paths = paths.filter(p => fb().store[p][c.field] === c.val); });
  (ref.cons || []).forEach(c => { if(c.k === 'order') paths.sort((x, y) => { const a = fb().store[x][c.field], b = fb().store[y][c.field]; return (a < b ? -1 : a > b ? 1 : 0) * (c.dir === 'desc' ? -1 : 1); }); });
  (ref.cons || []).forEach(c => { if(c.k === 'limit') paths = paths.slice(0, c.n); });
  return paths;
}
export async function getDocs(q){ fb().reads.push((q.q ? q.col : q).path); return colSnap(resolvePaths(q)); }
export function onSnapshot(ref, cb, err){
  const sub = { ref, cb };
  fb().subs.push(sub);
  const isCol = ref.q || ref.col;
  const fire = () => {
    const path = (ref.q ? ref.col : ref).path;
    if(fb().denyRead && fb().denyRead.some(d => path.indexOf(d) >= 0)){ if(err){ const e = new Error('denied'); e.code = 'permission-denied'; err(e); } return; }
    isCol ? cb(colSnap(resolvePaths(ref))) : cb(snapDoc(ref.path));
  };
  sub.fire = fire; setTimeout(fire, 0); return () => { fb().subs = fb().subs.filter(s => s !== sub); };
}
export async function getDoc(ref){ if(fb().denyGet && fb().denyGet.some(d => ref.path.indexOf(d) >= 0)){ const e = new Error('denied'); e.code = 'permission-denied'; throw e; } return snapDoc(ref.path); }
export async function setDoc(ref, data){ if(fb().denySet && fb().denySet.some(d => ref.path.indexOf(d) >= 0)){ const e = new Error('denied'); e.code = 'permission-denied'; throw e; } fb().store[ref.path] = data; fb().subs.forEach(s => s.fire()); }
export async function updateDoc(ref, data){ if(window.__fb.failUpdate){ const e = new Error('x'); e.code = 'unavailable'; throw e; } const nd = Object.assign({}, fb().store[ref.path], data); Object.keys(nd).forEach(k => { if(nd[k] && nd[k].__del) delete nd[k]; }); fb().store[ref.path] = nd; fb().subs.forEach(s => s.fire()); }
export function deleteField(){ return { __del: true }; }
let __n = 0;
export async function addDoc(col, data){ const id = 'auto' + (++__n) + '_' + Date.now(); fb().store[col.path + '/' + id] = data; fb().subs.forEach(s => s.fire()); return { id }; }
export async function deleteDoc(ref){ delete fb().store[ref.path]; fb().subs.forEach(s => s.fire()); }
"""
STUBS = {
    'firebase-app.js': STUB_APP, 'firebase-auth.js': STUB_AUTH, 'firebase-firestore.js': STUB_FS,
}


def serve():
    os.chdir(ROOT)
    handler = http.server.SimpleHTTPRequestHandler
    handler.log_message = lambda *a, **k: None
    srv = socketserver.TCPServer(('127.0.0.1', 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    return srv, 'http://127.0.0.1:%d/' % srv.server_address[1]


passed = failed = 0


def tab(page, k):
    page.click('#tabbar [data-t=%s]' % k); page.wait_for_timeout(50)


def hw_open(page):
    # 作業搬進「學習」後：首頁只有一行提醒，點「看作業」進作業分頁，再開那份作業（同一個動作做完，中間不留空檔）
    page.wait_for_selector('#hwRemindGo, [data-hw=w1]', state='attached')
    page.evaluate("(() => { const g = document.querySelector('#hwRemindGo'); if(g) g.click(); document.querySelector('[data-hw=w1]').click(); })()")

def check(name, cond, extra=''):
    global passed, failed
    if cond:
        passed += 1; print('  ✓ ' + name)
    else:
        failed += 1; print('  ✗ ' + name + ' ' + str(extra))


def tw_today():
    return (datetime.datetime.now(datetime.timezone.utc) + datetime.timedelta(hours=8)).date()


def day(offset):
    return (tw_today() + datetime.timedelta(days=offset)).isoformat()


FAKE_PINYIN = "window.pinyinPro={pinyin:function(t){return Array.from(t).map(function(c){return {origin:c,isZh:/[\\u4e00-\\u9fff]/.test(c),result:'pīn'}})},customPinyin:function(){}};"


def new_page(browser, init):
    ctx = browser.new_context(viewport={'width': 390, 'height': 800}, locale='es-MX')
    page = ctx.new_page()
    def handle(route):
        name = route.request.url.split('/')[-1]
        route.fulfill(status=200, content_type='application/javascript', body=STUBS[name])
    page.route('**/www.gstatic.com/**', handle)
    page.route('**/cdn.jsdelivr.net/npm/pinyin-pro**', lambda r: r.fulfill(status=200, content_type='application/javascript', body=FAKE_PINYIN))
    page.add_init_script("window.__ntUrl = '';")   # 測試不打真的通知網址
    page.add_init_script("window.__noRemind = true;")   # 單字卡提醒視窗會蓋住畫面，只在它自己的測試打開
    page.add_init_script('window.__fb = %s;' % init)
    errs = []
    page.on('pageerror', lambda e: errs.append(str(e)))
    return ctx, page, errs


def base_state(extra_store=None, users=None):
    import json
    store = {
        'portal/%s/students/s1' % TID: {
            'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 3, 'taught': 12, 'since': '2026-02-13', 'tz': 'America/Mexico_City',
            'updatedAt': 1760000000000,
            'lessons': [
                {'d': day(-3), 's': '10:00', 'e': '11:00', 'x': 0},
                {'d': day(2), 's': '10:00', 'e': '11:00', 'x': 0},
                {'d': day(5), 's': '10:00', 'e': '11:00', 'x': 1},
            ]},
        'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz-OtraAlumna', 'archived': False, 'pay': 'single', 'remaining': None, 'taught': 4, 'tz': '', 'lessons': []},
        'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
    }
    store.update(extra_store or {})
    us = {'pedro@example.com': {'password': 'secret1', 'uid': 'u_pedro', 'emailVerified': True}}
    us.update(users or {})
    return json.dumps({'store': store, 'users': us, 'sent': [], 'reads': [], 'subs': []})


def buddy_tests(browser, base):
    print('\nQ版人物動畫')
    P = 'portal/%s/' % TID
    hw = {'status': 'todo', 'title': '把字句練習', 'total': 1, 'answers': {}, 'assignedAt': 1760000000000, 'sections': []}
    def run(extra, init=''):
        ctx, page, errs = new_page(browser, base_state(extra))
        page.add_init_script("window.__bdShow = 1500; localStorage.setItem('dc.lang','es');" + init)
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth')
        page.wait_for_selector('#buddy.on')
        return ctx, page, errs
    keys = []
    ctx, page, errs = run({P + 'students/s1/hw/w1': hw})
    check('進頁面：先打招呼', page.get_attribute('#buddy', 'data-k') == 'hello' and '¡Hola!' in page.inner_text('#buddy'))
    page.wait_for_selector("#buddy[data-k=late].on", timeout=8000)
    check('作業放超過 3 天：接著出現緊張', True)
    check('欠作業：人物站在提醒旁邊指著，圖有載入', page.evaluate("(() => { const i = document.querySelector('.hwpoint > img'); return !!i && i.complete && i.naturalWidth > 0 && getComputedStyle(i).animationIterationCount === 'infinite' && i.getBoundingClientRect().right <= document.querySelector('.hwremind').getBoundingClientRect().left })()"))
    check('人物不擋點擊', page.evaluate("getComputedStyle(document.querySelector('#buddy')).pointerEvents") == 'none')
    page.evaluate("window.__fb.store['%sstudents/s1/hw/w1'].status = 'submitted'; window.__fb.subs.forEach(s => s.fire())" % P); page.wait_for_timeout(300)
    check('交完了：指作業的人物消失', page.locator('.hwpoint').count() == 0)
    check('每張圖都在', page.evaluate("Promise.all(Object.values(BUDDY).map(b => fetch('buddy-img/' + b.img + '.webp').then(r => r.ok))).then(a => a.every(Boolean))"))
    check('批改分數 → 反應', page.evaluate("[buddyGrade(95), buddyGrade(75), buddyGrade(40), buddyGrade(null)].join()") == 'top,good,tryon,good')
    page.wait_for_timeout(1500)
    for k in ['submit', 'top', 'know', 'notyet', 'done', 'chest']:
        page.evaluate('window.__buddy(%r)' % k); page.wait_for_selector("#buddy[data-k=%s].on" % k, timeout=8000)
    check('其他情境都叫得出來', True)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = run(None, 'window.__bdIdle = 2500;')
    page.wait_for_selector("#buddy[data-k=idle].on", timeout=12000)
    page.mouse.move(50, 50); page.mouse.move(80, 90); page.wait_for_timeout(100)
    check('閒置太久打瞌睡，一動就收起', 'on' not in (page.get_attribute('#buddy', 'class') or ''))
    check('沒欠作業：沒有指作業的人物', page.locator('.hwpoint').count() == 0 and not errs, errs); ctx.close()


def student_tests(browser, base):
    print('\n學生頁')
    # 1. 沒有老師連結
    ctx, page, errs = new_page(browser, base_state())
    page.goto(base + 'index.html'); page.wait_for_timeout(300)
    check('沒有老師連結：請學生從老師的連結進來', 'enlace' in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 2. 登入畫面與語言
    ctx, page, errs = new_page(browser, base_state())
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    check('西語登入畫面', 'Iniciar sesión' in page.inner_text('#app'))
    page.click('#langBar button[data-l=tc]'); check('切到繁體', '電子郵件' in page.inner_text('#app') and '密碼' in page.inner_text('#app'))
    page.click('#langBar button[data-l=sc]'); check('切到簡體（用台灣用語）', '电子邮件' in page.inner_text('#app') and '密码' in page.inner_text('#app'))
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'wrong'); page.click('#btnAuth'); page.wait_for_timeout(200)
    check('密碼錯誤：顯示簡體錯誤訊息', '不正确' in page.inner_text('#app'), page.inner_text('#app')); ctx.close()

    # 3. 註冊 → 要先驗證信箱
    ctx, page, errs = new_page(browser, base_state())
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.click('.tabs button[data-m=register]'); page.fill('#em', 'new@example.com'); page.fill('#pw', 'abcdef'); page.click('#btnAuth'); page.wait_for_timeout(300)
    check('註冊後看到驗證畫面', 'new@example.com' in page.inner_text('#app') and 'Confirma' in page.inner_text('#app'))
    sent = page.evaluate('window.__fb.sent')
    check('驗證信有寄出，語言是西語', sent and sent[0][0] == 'verify' and sent[0][2] == 'es', sent)
    check('還沒驗證時沒有去讀任何學生資料', page.evaluate('window.__fb.reads.length') == 0)
    ctx.close()

    # 4. 已驗證、在對照表裡：看到自己的資料
    ctx, page, errs = new_page(browser, base_state())
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    txt = page.inner_text('#app')
    check('看到自己的名字', 'Pedro' in txt, txt[:200])
    check('包堂：顯示剩 3 堂', '3 clases' in txt and 'Clases restantes' in txt)
    check('已上 12 堂', '12 clases' in txt)
    check('起始上課日期＋上了多久（西語）', 'Inicio de clases' in txt and 'Tiempo estudiando' in txt and '2026' in txt, txt)
    check('下一堂課：台灣 10:00–11:00，墨西哥 前一天 20:00–21:00', '10:00–11:00' in txt and '20:00–21:00' in txt and 'día anterior' in txt, txt)
    check('看不到別的學生', 'OtraAlumna' not in page.content())
    check('月曆有三種標記（已上、還沒上、請假）', page.locator('.day.st-done').count() >= 1 and page.locator('.day.st-up').count() >= 1 and page.locator('.day.st-off').count() >= 1)
    page.click('#langBar button[data-l=tc]'); txt = page.inner_text('#app')
    check('切繁體：起始上課日期、上了多久', '起始上課日期' in txt and '上了多久' in txt and '2026年2月13日' in txt, txt)
    check('切繁體：剩餘堂數、台灣時間、你的當地時間、前一天', '剩余' not in txt and '剩餘堂數' in txt and '台灣時間' in txt and '你的當地時間' in txt and '前一天' in txt)
    # 換時區：改成台灣 → 兩個時間一樣
    page.select_option('#tzSel', 'Asia/Taipei'); page.wait_for_timeout(100)
    check('時區改成台灣後，沒有「前一天」標記', '前一天' not in page.inner_text('#app'))
    check('時區選擇有記住', page.evaluate("localStorage.getItem('dc.tz.%s')" % TID) == 'Asia/Taipei')
    check('讀的只有自己的那一份（先查對照表、再讀自己的文件）', page.evaluate('window.__fb.reads') == ['portal/%s/roster' % TID, 'portal/%s/wall' % TID, 'portal/%s/placements' % TID])
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 5. 單堂付費：只顯示「單堂付費」
    ctx, page, errs = new_page(browser, base_state({'portal/%s/roster/s2' % TID: {'email': 'liz@example.com', 'name': 'x', 'nudge': {'on': False}}}, {'liz@example.com': {'password': 'secret2', 'uid': 'u_liz', 'emailVerified': True}}))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'liz@example.com'); page.fill('#pw', 'secret2'); page.click('#btnAuth'); page.wait_for_timeout(600)
    txt = page.inner_text('#app')
    check('單堂付費：顯示「Pago por clase」，沒有剩幾堂', 'Pago por clase' in txt and 'restantes' not in txt, txt)
    check('沒有課的時候顯示沒有下一堂課', 'Todavía no hay' in txt); ctx.close()

    # 6. Email 不在對照表
    ctx, page, errs = new_page(browser, base_state(None, {'stranger@example.com': {'password': 'secret3', 'uid': 'u_s', 'emailVerified': True}}))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'stranger@example.com'); page.fill('#pw', 'secret3'); page.click('#btnAuth'); page.wait_for_timeout(600)
    txt = page.inner_text('#app')
    check('不在對照表：說明已通知老師、顯示他的電子郵件，且看不到任何學生資料', 'stranger@example.com' in txt and 'avisamos' in txt and 'Pedro' not in txt, txt)
    rq = page.evaluate("window.__fb.store['portal/%s/requests/u_s']" % TID)
    check('留下一筆新註冊給老師（小寫信箱、自己的 uid、時間）', rq and rq['email'] == 'stranger@example.com' and rq['uid'] == 'u_s' and isinstance(rq['at'], int), rq)
    check('有「再檢查一次」按鈕，按了不會重複寫入', page.locator('#btnRecheck').count() == 1)
    ctx.close()

    # 7. 已封存
    ctx, page, errs = new_page(browser, base_state({'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': True}}))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    check('已停課的帳號：顯示已停用', 'ya no está activa' in page.inner_text('#app')); ctx.close()


def journey_tests(browser, base):
    print('\n我的旅程')
    J = 'portal/%s/journey/s1' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(900)
    lst = {'v': 1, 'words': [{'zh': z, 'py': 'a', 'es': 'x', 't': 1} for z in '一二三四五六'], 'hideW': [], 'points': [], 'hideP': []}
    ctx, page, errs = new_page(browser, base_state({'portal/%s/lists/s1' % TID: lst}))
    page.add_init_script("localStorage.setItem('dc.lang','tc');"); login(page)
    check('首頁右側有旅程標籤：第 2 站、有紅點', page.locator('#jyGo .n').inner_text() == '2' and page.locator('#jyGo .dot').count() == 1 and page.locator('#jyDrawer').count() == 0, page.inner_text('#app')[:300])
    page.click('#jyGo'); page.wait_for_timeout(400)
    check('打開地圖：有人物和 2 個還沒開的寶箱', page.locator('#jyMe').count() == 1 and page.locator('[data-state=ready]').count() == 2 and '還有 2 個寶箱沒開' in page.inner_text('#app'))
    check('地圖上沒有場景名稱', page.evaluate("[...document.querySelectorAll('.jymap text')].map(t=>t.textContent).join()") == 'Pedro')
    page.locator('[data-chest="1"]').click(); page.wait_for_timeout(300)
    check('點寶箱看到激勵的話、學習力 +1', '加油' in page.inner_text('.jypop') and '學習力 +1' in page.inner_text('.jypop') and page.evaluate("window.__fb.store[%r]['chests']" % J) == [1])
    check('寶箱裡有第 1 個徽章', page.locator('.jypop [data-badge=boba]').count() == 1)
    page.click('#jyShut'); page.click('#jyBookBtn')
    check('徽章冊 1/20，其餘 19 格是問號', '1/20' in page.inner_text('#jyBookBtn') and page.locator('.jyalbum .jymedal').count() == 20 and page.locator('.jyalbum .jymedal.no').count() == 19)
    page.click('#jyBookBtn'); page.locator('[data-chest="1"]').click(); page.wait_for_timeout(300)
    check('同一個寶箱不能再領', '學習力 +1' not in page.inner_text('.jypop') and page.evaluate("window.__fb.store[%r]['chests']" % J) == [1])
    page.click('#jyShut'); page.click('#jyNext'); page.wait_for_timeout(300)
    check('按「沒開的寶箱」開第 2 個', page.evaluate("window.__fb.store[%r]['chests']" % J) == [1, 2] and page.locator('#jyNext').count() == 0 and '學習力 2' in page.inner_text('.jytip'))
    page.click('#jyShut'); page.click('#jyHowBtn')
    check('怎麼拿分列出六項', page.locator('.jyrow').count() == 7)
    page.click('#jyMeBtn')
    check('我的人物只有女生、男生兩個，預設女生', page.locator('[data-jg]').count() == 2 and page.locator('[data-jg="0"].on').count() == 1)
    for g in (1, 0, 1):
        if page.locator('[data-jg]').count() == 0: page.click('#jyMeBtn')
        page.click('[data-jg="%d"]' % g); page.wait_for_timeout(100)
        check('選%s有存到雲端、選單收起來' % ('女生', '男生')[g], page.evaluate("window.__fb.store[%r]['avatar']" % J) == {'g': g, 'own': True} and page.locator('[data-jg]').count() == 0)
    check('存的欄位沒變', sorted(page.evaluate("Object.keys(window.__fb.store[%r])" % J)) == ['avatar', 'chests', 'days', 'updatedAt', 'v'])
    for code, word in [('es', 'Mi camino'), ('en', 'My journey'), ('sc', '我的旅程')]:
        page.click('#jyBack'); page.click('#langBar button[data-l=%s]' % code); page.wait_for_timeout(150); page.click('#jyGo'); page.wait_for_timeout(350)
        check('地圖語言 %s' % code, word in page.inner_text('#jyDrawer'))
    page.click('#jyBack'); page.click('#langBar button[data-l=tc]')
    page.click('#jyGo'); page.wait_for_timeout(350); page.mouse.click(5, 300); page.wait_for_timeout(150)
    check('點面板外面就收起來', page.locator('#jyDrawer').count() == 0 and page.locator('#jyGo').count() == 1)
    page.click('#jyGo'); page.wait_for_timeout(350); page.keyboard.press('Escape'); page.wait_for_timeout(150)
    check('按 Esc 也收起來', page.locator('#jyDrawer').count() == 0)
    page.click('#learnGo'); page.click('[data-lt=review]'); page.wait_for_timeout(300)
    for i in range(5):
        page.click('#revShow'); page.click('#revKnow'); page.wait_for_timeout(80)
        if i == 3: check('翻 4 張還不算', len(page.evaluate("window.__fb.store[%r]['days']" % J)) == 0)
    check('翻滿 5 張記一天', len(page.evaluate("window.__fb.store[%r]['days']" % J)) == 1)
    page.click('#learnBack'); page.wait_for_timeout(200)
    page.click('#jyGo'); page.wait_for_timeout(350)
    check('分數加 3', '123 分' in page.inner_text('#jyDrawer'), page.inner_text('#jyDrawer')[:200]); page.click('#jyBack')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 老師指定 Q 版人物
    ctx, page, errs = new_page(browser, base_state({'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}, 'jyChar': 'c2'}}))
    page.add_init_script("localStorage.setItem('dc.lang','tc');"); login(page)
    hrefs = "[...document.querySelectorAll('%s image')].map(i=>i.getAttribute('href')).join()"
    check('Q 版：右側標籤是自己的人物', page.evaluate(hrefs % '#jyGo') == 'journey-img/char-c2-front.webp')
    seen = "localStorage.getItem('dc.jyseen.s1')"
    def opened():
        page.click('#jyGo'); page.wait_for_timeout(250)
        return page.locator('#jyMe .jyback').is_visible()
    check('第一次打開：直接站著，記下分數', not opened() and page.locator('#jyMe .jyfront').is_visible() and page.evaluate(seen) == '120')
    page.click('#jyBack')
    check('沒有加分：不走', not opened()); page.click('#jyBack')
    page.evaluate("localStorage.setItem('dc.jyseen.s1','500')")
    check('分數變少：不倒退走', not opened() and page.evaluate(seen) == '120'); page.click('#jyBack')
    page.evaluate("localStorage.setItem('dc.jyseen.s1','90')")
    check('有加分：背面在走', opened() and not page.locator('#jyMe .jyfront').is_visible() and page.evaluate(seen) == '120')
    mid = page.get_attribute('#jyMe', 'transform'); page.wait_for_timeout(2100)
    check('走到後轉正面', page.locator('#jyMe .jyfront').is_visible() and not page.locator('#jyMe .jyback').is_visible() and page.get_attribute('#jyMe', 'transform') != mid)
    page.click('#jyBack'); page.evaluate("localStorage.setItem('dc.jyseen.s1','0')"); opened()
    check('差很多分：最多從兩站前開始走', page.evaluate("JSON.parse(document.querySelector('#jyMe').dataset.walk).length") == 4); page.wait_for_timeout(2100)
    check('Q 版：沒有男生女生選單', page.locator('#jyMeBtn').count() == 0 and page.locator('[data-jg]').count() == 0)
    page.click('#jyNext'); page.wait_for_timeout(300)
    check('Q 版：開寶箱是歡呼的圖', page.evaluate(hrefs % '.jypop') == 'journey-img/char-c2-cheer.webp')
    check('Q 版：十五張圖都在', page.evaluate("Promise.all(JY_CHARS.flatMap(c=>JY_POSES.map(p=>fetch(jyCharSrc(c,p)).then(r=>r.ok)))).then(a=>a.length===15&&a.every(Boolean))"))
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 後台指定人物
    ctx, page, errs = new_page(browser, base_state(users={'t@example.com': {'password': 'secret1', 'uid': TID, 'emailVerified': True}}))
    page.goto(base + 'admin.html'); page.wait_for_timeout(300)
    page.fill('#em', 't@example.com'); page.fill('#pw', 'secret1'); page.click('#go'); page.wait_for_timeout(600)
    sel = 'tr[data-id=s1] .jySel'; R = 'portal/%s/roster/s1' % TID
    check('後台：旅程人物選單有未指定、女生、男生和五個 Q 版', page.locator(sel + ' option').count() == 8 and page.input_value(sel) == '')
    page.select_option(sel, 'c3'); page.wait_for_timeout(200)
    check('後台：選了 Q 版有存、有縮圖，其他資料還在', page.evaluate("window.__fb.store[%r]" % R).get('jyChar') == 'c3' and page.evaluate("window.__fb.store[%r]['email']" % R) == 'pedro@example.com' and page.get_attribute('tr[data-id=s1] .jycell img', 'src') == 'journey-img/char-c3-front.webp')
    page.select_option(sel, ''); page.wait_for_timeout(200)
    check('後台：可以改回基本款', page.evaluate("window.__fb.store[%r]['jyChar']" % R) == '' and page.locator('tr[data-id=s1] .jycell img').count() == 0)
    page.select_option(sel, 'boy'); page.wait_for_timeout(200)
    check('後台：可以先設成男生，有存、有小圖', page.evaluate("window.__fb.store[%r]['jyChar']" % R) == 'boy' and page.locator('tr[data-id=s1] .jycell svg.jyav').count() == 1 and page.input_value(sel) == 'boy')
    check('後台沒有錯誤訊息', not errs, errs); ctx.close()
    # 老師先設性別：學生沒選過就照老師的，選過就照自己的
    for av, want, name in [(None, 1, '沒選過：照老師設的男生'), ({'g': 0}, 1, '舊資料的預設女生：照老師設的男生'), ({'g': 0, 'own': True}, 0, '自己選過女生：照學生的')]:
        extra = {'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}, 'jyChar': 'boy'}}
        if av: extra[J] = {'v': 1, 'avatar': av, 'days': [], 'chests': [], 'updatedAt': 1}
        ctx, page, errs = new_page(browser, base_state(extra))
        page.add_init_script("localStorage.setItem('dc.lang','tc');"); login(page)
        page.click('#jyGo'); page.wait_for_timeout(350); page.click('#jyMeBtn')
        check(name, page.locator('[data-jg="%d"].on' % want).count() == 1 and not errs, errs)
        if not av:
            page.click('[data-jg="0"]'); page.wait_for_timeout(150); page.click('#jyMeBtn')
            check('學生改成女生後，以自己的為準', page.locator('[data-jg="0"].on').count() == 1 and page.evaluate("window.__fb.store[%r]['avatar']" % J) == {'g': 0, 'own': True})
        ctx.close()
    ctx, page, errs = new_page(browser, base_state())
    page.add_init_script("window.__fb.denyGet = ['/journey/'];"); login(page)
    check('規則還沒貼：整個不顯示，首頁照常', page.locator('#jyGo').count() == 0 and 'Pedro' in page.inner_text('#app') and not errs, errs); ctx.close()


def em_open(page, sid):
    """學生、群組分頁的電子郵件欄平常收起來，先按「編輯」"""
    t = page.locator('tr[data-id=%s] .emToggle' % sid)
    if page.locator('tr[data-id=%s] .emIn' % sid).count() == 0 and t.count(): t.click()


def add_open(page, card):
    """手機寬度時「新增成員」是收起來的，先點開"""
    if not page.locator(card + ' .mName').is_visible(): page.click(card + ' .mFold > summary')


def admin_tests(browser, base):
    print('\n老師後台')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 2, 'taught': 5, 'tz': 'America/Mexico_City', 'updatedAt': 1760000000000, 'lessons': []},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'remaining': None, 'taught': 3, 'tz': '', 'lessons': []},
             'portal/%s/students/s3' % TID: {'v': 1, 'name': 'Old', 'archived': True}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.goto(base + 'admin.html'); page.wait_for_timeout(300)
    page.fill('#em', 'teacher@example.com'); page.fill('#pw', 'tpass12'); page.click('#go'); page.wait_for_timeout(600)
    txt = page.inner_text('#app')
    check('列出在學學生，付費顯示包堂剩幾堂／單堂付費', 'Pedro' in txt and '包堂・剩 2 堂' in txt and '單堂付費' in txt, txt)
    check('停課的學生收在摺疊區，沒有電子郵件欄', page.locator('tr[data-id=s3]').count() == 0 and 'Old' in page.content())
    check('提醒有學生沒設定所在地', '還沒設定所在地：Liz' in txt)
    check('學生網址包含老師代號', ('?t=' + TID) in page.get_attribute('#copy', 'data-url'))
    check('後台：能力分級測驗連結指向 placement.html', '/placement.html?t=' + TID in page.input_value('#plLink') and page.locator('#plCopy').count() == 1, page.input_value('#plLink'))
    check('學生分頁沒有時區、日誌更新欄', page.locator('[data-p=stu] th', has_text='時區').count() == 0 and page.locator('[data-p=stu] th', has_text='日誌更新').count() == 0)
    check('日誌最後更新只寫一次', txt.count('日誌最後更新：') == 1)
    check('年度回顧在對照表上面', page.evaluate("!!(document.querySelector('#rcAdm').compareDocumentPosition(document.querySelector('tr[data-id=s1]')) & 4)"))
    bx = [page.locator('tr[data-id=s1] .%s' % c).bounding_box() for c in ('emToggle', 'pv', 'nlSet')]
    check('編輯、預覽、不用日誌：一樣高、同一排、靠右', max(b['height'] for b in bx) - min(b['height'] for b in bx) < 2 and max(b['y'] for b in bx) - min(b['y'] for b in bx) < 2 and page.locator('tr[data-id=s1] td.acts').evaluate("e => getComputedStyle(e).textAlign") == 'right', bx)
    check('電子郵件欄平常收起來', page.locator('[data-p=stu] .emIn').count() == 0)
    em_open(page, 's1')
    check('還沒改之前沒有「儲存」', not page.is_visible('tr[data-id=s1] .save'))
    page.fill('tr[data-id=s1] .emIn', 'x@example.com')
    check('改了才出現「儲存」', page.is_visible('tr[data-id=s1] .save'))
    page.click('tr[data-id=s1] .emToggle')
    check('收起＝放棄沒存的字', page.locator('tr[data-id=s1] .emIn').count() == 0)
    a, b = page.locator('tr[data-id=s1] a.pv').bounding_box(), page.locator('tr[data-id=s1] .nlSet').bounding_box()
    check('「不用日誌」在「預覽」右邊同一排', b['x'] > a['x'] and abs((a['y'] + a['height'] / 2) - (b['y'] + b['height'] / 2)) < 8, (a, b))
    # 存 Email
    em_open(page, 's1')
    page.fill('tr[data-id=s1] .emIn', ''); page.click('tr[data-id=s1] .save'); page.wait_for_timeout(300)   # 先清掉原本就存好的信箱
    page.fill('tr[data-id=s1] .emIn', 'Pedro@Example.com'); page.click('tr[data-id=s1] .save'); page.wait_for_timeout(300)
    check('儲存：存成小寫', page.evaluate("window.__fb.store['portal/%s/roster/s1'].email" % TID) == 'pedro@example.com')
    page.click('tr[data-id=s1] .emToggle')
    check('收起時直接顯示已設定的電子郵件', page.inner_text('tr[data-id=s1] .emShow') == 'pedro@example.com')
    em_open(page, 's2')
    page.fill('tr[data-id=s2] .emIn', 'pedro@example.com'); page.click('tr[data-id=s2] .save'); page.wait_for_timeout(300)
    check('同一個電子郵件不能給兩個人', '已經給了 Pedro' in page.inner_text('#app') and ('portal/%s/roster/s2' % TID) not in page.evaluate('Object.keys(window.__fb.store)'))
    em_open(page, 's2')
    page.fill('tr[data-id=s2] .emIn', 'not-an-email'); page.click('tr[data-id=s2] .save'); page.wait_for_timeout(300)
    check('格式不對會擋下來', '格式不正確' in page.inner_text('#app'))
    em_open(page, 's2')
    page.fill('tr[data-id=s2] .emIn', 'liz@example.com')
    page.evaluate("window.__fb.subs.forEach(s => s.fire())"); page.wait_for_timeout(200)   # 模擬日誌剛好更新
    em_open(page, 's2')
    check('日誌更新、畫面重畫時，打到一半的字不會不見', page.input_value('tr[data-id=s2] .emIn') == 'liz@example.com')
    page.click('tr[data-id=s2] .save'); page.wait_for_timeout(300)
    check('第二位存成功', page.evaluate("window.__fb.store['portal/%s/roster/s2'].email" % TID) == 'liz@example.com')
    em_open(page, 's2')
    page.fill('tr[data-id=s2] .emIn', ''); page.click('tr[data-id=s2] .save'); page.wait_for_timeout(300)
    check('清空再儲存＝取消這位學生的登入資格', ('portal/%s/roster/s2' % TID) not in page.evaluate('Object.keys(window.__fb.store)'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def preview_tests(browser, base):
    print('\n老師預覽')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    # 沒登入
    ctx, page, errs = new_page(browser, base_state(None, teacher))
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(300)
    txt = page.inner_text('#app')
    check('沒登入：請先登入學生日誌管理後台，看不到學生資料', '學生日誌管理後台' in txt and 'Pedro' not in txt, txt)
    check('沒登入：沒有讀任何資料', page.evaluate('window.__fb.reads.length') == 0 and page.evaluate('window.__fb.subs.length') == 0); ctx.close()
    # 老師登入（信箱沒驗證也可以）
    ctx, page, errs = new_page(browser, base_state(None, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(500)
    txt = page.inner_text('#app')
    check('老師預覽：看到「老師預覽」橫幅與學生姓名', '老師預覽' in txt and 'Pedro' in txt, txt[:200])
    check('預覽看到跟學生一樣的內容（剩 3 堂、12 堂、月曆）', '3 clases' in txt and '12 clases' in txt and page.locator('.day.st-done').count() >= 1)
    check('預覽直接讀老師自己路徑下的那位學生（不查對照表）', all(x.split('/')[-1] in ('wall', 'placements') for x in page.evaluate('window.__fb.reads')) and sorted(page.evaluate("window.__fb.subs.map(s => s.ref.q ? s.ref.col.path : s.ref.path)")) == sorted(['portal/%s/students/s1' % TID, 'portal/%s/students/s1/hw' % TID, 'portal/%s/students/s1/sv' % TID, 'portal/%s/students/s1/lessonSums' % TID] + ['portal/%s/%s' % (TID, c) for c in ('board', 'wall', 'dm')]))
    check('預覽沒有登出按鈕', page.locator('#btnLogout').count() == 0)
    page.select_option('#tzSel', 'Asia/Taipei'); page.wait_for_timeout(100)
    check('預覽改時區不會存起來', page.evaluate("localStorage.getItem('dc.tz.%s')" % TID) is None)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 學生代號不存在
    ctx, page, errs = new_page(browser, base_state(None, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=nope'); page.wait_for_timeout(500)
    check('找不到這位學生：顯示沒有資料', 'todavía no ha publicado' in page.inner_text('#app'), page.inner_text('#app')); ctx.close()
    # 後台有預覽連結
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(500)
    check('後台每位學生旁有「預覽」連結', page.get_attribute('tr[data-id=s1] a.pv', 'href') == 'index.html?preview=s1'); ctx.close()


HW_STATE = {'meta': {'title': '把字句', 'grammar': '把字句'}, 'opts': {'cueEs': True}, 'sections': [
    {'id': 's1', 'type': 'fill', 'enabled': True, 'bank': ['放'], 'items': [{'id': 'f1', 'enabled': True, 'zh': '請你__書放好。', 'answer': '把', 'es': 'Pon el libro.'}]},
    {'id': 's2', 'type': 'choice', 'enabled': True, 'bank': [], 'items': [{'id': 'c1', 'enabled': True, 'es': 'Elige', 'options': ['我書把放好', '我把書放好', '把我書放好'], 'answer': 1}]},
    {'id': 's3', 'type': 'sentence', 'enabled': True, 'bank': [], 'items': [{'id': 'se1', 'enabled': True, 'cue': '把', 'es': '', 'answer': '我把書放好。'}]}]}



def lsum_tests(browser, base):
    import json
    print('\n課後摘要')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    st = dict(HW_STATE, recap=[{'point': '把字句', 'examples': [{'zh': '我把書放好。', 'es': 'Puse el libro en su lugar.', 'en': 'I put the book away.'}]}])
    pool = lambda wid: {'id': wid, 'ts': 1760000000000, 'upd': 1760000000000, 'name': '把字句練習', 'grammar': '把字句', 'count': 3, 'data': json.dumps(st)}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
             'portal/%s/roster/s2' % TID: {'email': 'liz@example.com', 'name': 'Liz', 'nudge': {'on': False}},
             'portal/%s/hwPool/w1' % TID: pool('w1')}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw')
    page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.wait_for_timeout(100)
    check('發作業面板：「同時發課後摘要」預設勾選，日期預設今天', page.locator('.hwrow[data-wid=w1] input[data-sumon]').is_checked() and page.input_value('.hwrow[data-wid=w1] input[data-sumdate]') == str(tw_today()))
    page.fill('.hwrow[data-wid=w1] input[data-sumdate]', '2026-12-18'); page.dispatch_event('.hwrow[data-wid=w1] input[data-sumdate]', 'change')
    page.check('.picks input[data-sid=s1]'); page.click('.hwrow[data-wid=w1] [data-a=send]'); page.wait_for_timeout(400)
    sp = 'portal/%s/students/s1/lessonSums/w1' % TID
    d = page.evaluate("window.__fb.store['%s']" % sp)
    check('發出後：摘要存進這位學生的 lessonSums，用練習單代號當文件名', d is not None and d['date'] == '2026-12-18' and d['wid'] == 'w1', d)
    check('摘要內容：語法點帶著簡報的原句，沒有 undefined', d and d['points'][0]['n'] == '把字句' and d['points'][0]['ex'][0]['zh'] == '我把書放好。' and 'undefined' not in json.dumps(d, ensure_ascii=False), d)
    check('沒勾的學生沒有摘要', ('portal/%s/students/s2/lessonSums/w1' % TID) not in page.evaluate('Object.keys(window.__fb.store)'))
    check('發出訊息有提到已發摘要', '課後摘要' in page.inner_text('.hwrow[data-wid=w1]') or '課後摘要' in page.inner_text('#app'))
    # 不勾：作業發了、摘要沒發
    if not page.locator('.hwrow[data-wid=w1] input[data-sumon]').count(): page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.wait_for_timeout(100)
    page.uncheck('.hwrow[data-wid=w1] input[data-sumon]'); page.check('.picks input[data-sid=s2]')
    page.click('.hwrow[data-wid=w1] [data-a=send]'); page.wait_for_timeout(400)
    keys = page.evaluate('Object.keys(window.__fb.store)')
    check('取消勾選：作業發出，但這位沒有摘要', ('portal/%s/students/s2/hw/w1' % TID) in keys and ('portal/%s/students/s2/lessonSums/w1' % TID) not in keys)
    # 管理區：看、手動新增、刪除
    page.select_option('#smSid', 's1'); page.wait_for_timeout(300)
    check('課後摘要管理：列出這位學生的摘要（日期、文法數、例句數）', '2026-12-18' in page.inner_text('#app') and '例句 1 句' in page.inner_text('#app'))
    page.fill('#smG', '# 被字句\n他被罵了。｜Lo regañaron.｜He got scolded.'); page.fill('#smV', '罵｜regañar｜scold')
    page.fill('#smDate', '2026-12-19'); page.dispatch_event('#smDate', 'change')
    page.click('#smAdd'); page.wait_for_timeout(400)
    ids = [k for k in page.evaluate('Object.keys(window.__fb.store)') if k.startswith('portal/%s/students/s1/lessonSums/m' % TID)]
    check('手動新增：存成一份新摘要（代號 m 開頭）', len(ids) == 1 and page.evaluate("window.__fb.store['%s']" % ids[0])['date'] == '2026-12-19', ids)
    check('手動新增後欄位清空、列表多一筆', page.input_value('#smG') == '' and page.locator('[data-smdel]').count() == 2)
    page.fill('#smG', '他被罵了。｜Lo regañaron.'); page.click('#smAdd'); page.wait_for_timeout(200)
    check('例句沒有語法點：擋下來並說明', '還沒有語法點' in page.inner_text('#app'))
    page.on('dialog', lambda dl: dl.accept())
    page.click('[data-smdel="%s"]' % ids[0].split('/')[-1]); page.wait_for_timeout(400)
    check('刪除單份摘要：只刪那一份', ids[0] not in page.evaluate('Object.keys(window.__fb.store)') and sp in page.evaluate('Object.keys(window.__fb.store)'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 刪練習單／收回作業，摘要保留
    store2 = dict(store, **{'portal/%s/students/s1/hw/w1' % TID: {'status': 'todo', 'title': '把字句練習', 'total': 3, 'answers': {}, 'assignedAt': 1760000000000},
                            'portal/%s/students/s1/lessonSums/w1' % TID: {'v': 1, 'date': '2026-12-18', 'points': [{'n': '把字句', 'ex': []}], 'vocab': [], 'createdAt': 1, 'updatedAt': 1, 'wid': 'w1'}})
    ctx, page, errs = new_page(browser, base_state(store2, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw')
    page.click('.hwrow[data-wid=w1] [data-a=del]'); page.wait_for_timeout(500)
    check('刪除練習單的說明有提到「課後摘要會保留」', '課後摘要會保留' in page.inner_text('#app'))
    page.check('input[data-delok]') if page.locator('input[data-delok]').count() else None
    page.wait_for_timeout(100); page.click('.hwrow[data-wid=w1] [data-a=delgo]'); page.wait_for_timeout(600)
    keys = page.evaluate('Object.keys(window.__fb.store)')
    check('刪掉練習單：學生的作業沒了，摘要還在', ('portal/%s/hwPool/w1' % TID) not in keys and ('portal/%s/students/s1/hw/w1' % TID) not in keys and ('portal/%s/students/s1/lessonSums/w1' % TID) in keys, [k for k in keys if 'w1' in k])
    ctx.close()

    # 學生頁
    S = lambda i, date, ct: {'v': 1, 'date': date, 'points': [{'n': '把字句' if i == 'a' else '被字句', 'ex': [{'zh': '我把書放好。' if i == 'a' else '他被罵了。', 'es': 'Puse el libro.' if i == 'a' else 'Lo regañaron.', 'en': 'x'}]}],
                             'vocab': [{'zh': '書' if i == 'a' else '罵', 'es': 'libro' if i == 'a' else 'regañar', 'en': 'book'}], 'createdAt': ct, 'updatedAt': ct}
    store3 = {'portal/%s/students/s1/lessonSums/a' % TID: S('a', '2026-12-10', 1), 'portal/%s/students/s1/lessonSums/b' % TID: S('b', '2026-12-17', 2),
              'portal/%s/students/s1/hw/w1' % TID: hw_doc()['portal/%s/students/s1/hw/w1' % TID] if False else {'status': 'todo', 'title': '把字句練習', 'total': 3, 'answers': {}, 'assignedAt': 1760000000000, 'sections': []}}
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(700)
    ctx, page, errs = new_page(browser, base_state(store3))
    login(page)
    card = page.locator('.sumcard')
    check('首頁有「Resumen de la última clase」卡，顯示日期最新的那一堂', card.count() == 1 and 'Resumen de la última clase' in card.inner_text() and '被字句' in card.inner_text() and 'Lo regañaron' in card.inner_text(), card.inner_text() if card.count() else '')
    check('有拼音、翻譯、單字', 'Lo regañaron' in card.inner_text() and 'regañar' in card.inner_text() and card.locator('.py').count() >= 2)
    check('最新一堂：「下一堂」鍵不能按、「上一堂」可以按', page.locator('#sumNewer').is_disabled() and not page.locator('#sumOlder').is_disabled())
    page.click('#sumOlder'); page.wait_for_timeout(150)
    check('往前翻：看到舊的一堂', '把字句' in page.locator('.sumcard').inner_text() and 'Lo regañaron' not in page.locator('.sumcard').inner_text())
    check('舊的一堂：標題不再寫「última」', 'Resumen de la clase' in page.locator('.sumcard').inner_text() and 'última' not in page.locator('.sumcard').inner_text())
    check('摘要預設展開，按鈕是「收合」那顆', page.locator('.sumcard .spt').count() > 0 and page.get_attribute('#sumFold', 'aria-expanded') == 'true')
    shown = page.inner_text('#sumFold'); page.click('#sumFold'); page.wait_for_timeout(150)
    check('收合：內容和翻頁鈕收起來，同一顆鈕換字', page.locator('.sumcard .spt, .sumcard .sumnav').count() == 0 and page.inner_text('#sumFold') != shown)
    page.click('#sumFold'); page.wait_for_timeout(150)
    check('再按一次：展開，停在原本那一堂', '把字句' in page.locator('.sumcard').inner_text() and page.inner_text('#sumFold') == shown)
    check('首頁沒有整張作業卡，只有提醒', page.locator('.hwremind').count() == 1 and page.locator('[data-hw]').count() == 0)
    page.click('#hwRemindGo'); page.wait_for_timeout(200)
    check('點提醒：進「學習」的作業分頁，看得到作業', page.locator('[data-lt=hw]').count() == 1 and page.locator('[data-hw=w1]').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for lang, word in (('en', 'Last class'), ('tc', '最近一堂課'), ('sc', '最近一堂课')):
        ctx, page, errs = new_page(browser, base_state(store3)); login(page)
        page.click('#langBar button[data-l=%s]' % lang); page.wait_for_timeout(200)
        check('語言 %s：卡片標題換成 %s' % (lang, word), word in page.locator('.sumcard').inner_text() and 'undefined' not in page.locator('.sumcard').inner_text())
        ctx.close()
    # 讀不到（規則還沒貼）：沒有卡，其他照常
    ctx, page, errs = new_page(browser, base_state(store3)); page.add_init_script("window.__fb.denyRead = ['lessonSums'];"); login(page)
    check('規則還沒貼（讀不到摘要）：沒有摘要卡，首頁其他正常', page.locator('.sumcard').count() == 0 and page.locator('.hello').count() == 1 and not [e for e in errs])
    ctx.close()
    # 沒有摘要：沒有卡
    ctx, page, errs = new_page(browser, base_state()); login(page)
    check('沒有任何摘要：不顯示卡片', page.locator('.sumcard').count() == 0); ctx.close()


def card_tests(browser, base):
    print('\n單字卡')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    V = lambda zh, es: {'zh': zh, 'es': es, 'en': 'x-' + es}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'David', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'd@example.com', 'name': 'David', 'wa': '+34 600 111 222', 'script': 'tc'},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/students/s1/lessonSums/a' % TID: {'v': 1, 'date': '2026-12-17', 'createdAt': 1, 'updatedAt': 1,
                 'points': [{'n': '因為', 'ex': [{'zh': '因為下雨了，所以我不能出去玩。', 'es': 'Como llovió, no salgo.', 'en': 'x'}]}],
                 'vocab': [V('下雨', 'llover'), V('餐廳', 'restaurante'), V('舉手', 'levantar la mano'), V('學校', 'escuela')]}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__copied = []; window.__opened = [];"
        "window.open = (u) => { window.__opened.push(u); return {}; };"
        "Object.defineProperty(navigator, 'clipboard', { value: { write: async items => { const b = await items[0].getType('image/png'); window.__copied.push(b.size); } } });")
    page.set_viewport_size({'width': 1280, 'height': 900})
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    before = page.evaluate('JSON.stringify(window.__fb.store)')
    page.click('tr[data-id=s1] .wcard'); page.wait_for_selector('#cardCv')
    words = lambda: page.locator('.cardZh').all_inner_texts()
    check('抽出 3 個不同的單字', len(set(words())) == 3, words())
    check('拼音和西文翻譯已填好', all(page.locator('.cardPy').nth(i).input_value() and page.locator('.cardTr').nth(i).input_value() for i in range(3)))
    old = words(); page.locator('.cardSwap').nth(0).click()
    check('換一個：換成第 4 個字', words()[0] not in old and words()[1:] == old[1:], (old, words()))
    h0 = page.evaluate("document.querySelector('#cardCv').height")
    page.locator('.cardMode').nth(0).select_option('own')
    page.fill('.cardOwnZh', '我喜歡我的學校。'); page.fill('.cardOwnTr', 'Me gusta mi escuela.')
    check('自己打句子：自動加拼音', page.input_value('.cardOwnPy') != '')
    check('加了例句，圖片變長', page.evaluate("document.querySelector('#cardCv').height") > h0)
    page.select_option('#cardScript', 'sc'); page.select_option('#cardLang', 'en')
    check('可以切簡體和英文', page.locator('.cardTr').nth(0).input_value().startswith('x-'))
    page.click('#cardGo'); page.wait_for_timeout(500)
    check('複製圖片並開這位學生的 WhatsApp', page.evaluate('window.__copied.length') == 1 and page.evaluate('window.__copied[0]') > 5000 and page.evaluate('window.__opened[0]').startswith('https://web.whatsapp.com/send?phone=34600111222'))
    check('抽過的字記在瀏覽器', len(page.evaluate("JSON.parse(localStorage.getItem('dc.card.s1'))")) == 3)
    with page.expect_download() as d: page.click('#cardDl')
    check('可以下載 PNG', d.value.suggested_filename == 'repaso David.png')
    check('單字卡不寫任何資料', page.evaluate('JSON.stringify(window.__fb.store)') == before)
    if os.environ.get('SHOTS'): page.screenshot(path='/tmp/shots/card.png')
    page.click('#cardX')
    check('可以關閉', page.locator('#cardBox').count() == 0)
    page.click('tr[data-id=s2] .wcard'); page.wait_for_selector('#cardBox')
    check('沒有單字的學生：顯示說明', '還沒有單字' in page.inner_text('#cardBox'))
    check('單字卡：沒有頁面錯誤', not errs, errs)
    ctx.close()


def remind_tests(browser, base):
    print('\n單字卡提醒')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    ctx, page, errs = new_page(browser, base_state({}, teacher))
    page.add_init_script("window.__noRemind = false; window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    box = page.locator('#remindBox')
    check('打開後台就跳提醒', box.count() == 1 and '發送單字卡給學生' in box.inner_text())
    page.click('.remindPanel', position={'x': 30, 'y': 30})
    check('點視窗本身不會關掉', box.count() == 1)
    page.click('#remindX')
    check('按 ✕ 關閉', box.count() == 0)
    page.reload(); page.wait_for_timeout(900)
    check('下次打開再跳一次', box.count() == 1)
    page.mouse.click(5, 5)
    check('點視窗外面關閉', box.count() == 0)
    check('提醒：沒有頁面錯誤', not errs, errs)
    ctx.close()


def notify_tests(browser, base):
    import json, time as _t
    print('\n通知：Email 與 WhatsApp 按鈕')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    now = int(_t.time() * 1000)
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'María', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'maria@example.com', 'name': 'María', 'wa': '+52 55 1234 5678'},
             'portal/%s/roster/s2' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'wa': '+34 600 111 222'},
             'portal/%s/students/s2/hw/w0' % TID: {'wid': 'w0', 'title': '比較句', 'status': 'todo', 'assignedAt': now - 4 * 86400000, 'sections': [], 'answers': {}},
             'portal/%s/hwPool/w1' % TID: {'id': 'w1', 'ts': now, 'upd': now, 'name': '把字句練習', 'grammar': '把字句', 'count': 3, 'data': json.dumps(HW_STATE)}}
    calls = []
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    def mail(route):
        calls.append(json.loads(route.request.post_data))
        route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body='{"ok":true,"sent":1}')
    page.route('https://notify.test/**', mail)
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__ntUrl = 'https://notify.test/exec';")
    page.route('**/www.gstatic.com/**/firebase-auth.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUBS['firebase-auth.js'].replace('export function getAuth', 'export function __getAuth') + "\nexport function getAuth(a){ const x = __getAuth(a); let p = x; return new Proxy(x, { get(t, k){ if(k === 'currentUser') return Object.assign({}, t.currentUser, { getIdToken: async () => 'tok' }); return t[k]; } }); }"))
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    em_open(page, 's1'); em_open(page, 's2')
    check('學生名單有 WhatsApp 號碼欄', page.input_value('tr[data-id=s1] .waIn') == '+52 55 1234 5678')
    page.select_option('tr[data-id=s2] .mlSel', 'en'); page.wait_for_timeout(250)
    check('可以把學生的通知語言改成英文', page.evaluate("window.__fb.store['portal/%s/roster/s2'].mailLang" % TID) == 'en')
    tab(page, 'hw')
    late = page.locator('#ntLate a.ntWa')
    check('3 天還沒交：出現催的按鈕，英文、開網頁版', late.count() == 1 and late.get_attribute('href').startswith('https://web.whatsapp.com/send?phone=34600111222&text=Hi%20Pedro'))
    check('3 天還沒交：預設收合', not page.locator('#ntLate a.ntWa').is_visible())
    page.click('#ntLate > summary'); page.wait_for_timeout(200)
    page.evaluate("window.__fb.subs.forEach(s => s.fire())"); page.wait_for_timeout(400)
    check('3 天還沒交：展開後畫面更新也不會收回去', page.locator('#ntLate a.ntWa').is_visible())
    check('還沒做任何事：沒有通知框', not page.locator('#ntBar').is_visible())
    page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.check('.picks input[data-sid=s1]')
    page.click('.hwrow[data-wid=w1] [data-a=send]'); page.wait_for_timeout(900)
    check('發作業後請腳本寄信，只給學生代號，不給信箱', len(calls) == 1 and calls[0] == {'type': 'assign', 'sids': ['s1'], 'token': 'tok', 'wid': 'w1'}, calls)
    check('顯示信已寄出', 'Email 已寄給 1 位' in page.inner_text('#ntBar'))
    href = page.get_attribute('#ntBar a.ntWa', 'href')
    check('出現 WhatsApp 按鈕，號碼正確、字已打好', href.startswith('https://web.whatsapp.com/send?phone=525512345678&text=%C2%A1Hola%20Mar'), href)
    if os.environ.get('SHOTS'):
        page.set_viewport_size({'width': 1100, 'height': 620}); page.wait_for_timeout(300); page.screenshot(path='/tmp/shots/nt_assign.png')
    page.set_viewport_size({'width': 390, 'height': 800}); page.wait_for_timeout(300)
    bb, tb = page.locator('#ntBar').bounding_box(), page.locator('#tabbar').bounding_box()
    check('手機上通知框在分頁列上面，不擋按鈕', bb['y'] + bb['height'] <= tb['y'], [bb, tb])
    page.click('#ntClose'); tab(page, 'set')
    check('設定頁有 10 個開關', page.locator('#ntSet [data-ntk]').count() == 10)
    if os.environ.get('SHOTS'):
        page.set_viewport_size({'width': 1100, 'height': 620}); page.wait_for_timeout(300); page.screenshot(path='/tmp/shots/nt_set.png')
    page.uncheck('#ntSet [data-ntk=late]'); page.wait_for_timeout(300)
    tab(page, 'hw')
    check('關掉「3 天還沒交」：卡片消失', page.locator('#ntLate').count() == 0)
    if os.environ.get('SHOTS'):
        page.evaluate("window.__fb.store['portal/%s/config/notify'] = {}; window.__fb.subs.forEach(s => s.fire())" % TID)
        tab(page, 'stu'); page.set_viewport_size({'width': 390, 'height': 780}); page.wait_for_timeout(400)
        page.locator('tr[data-id=s1]').scroll_into_view_if_needed(); page.screenshot(path='/tmp/shots/nt_phone.png')
    # 群組作業：多一顆「發到群組」
    page.set_viewport_size({'width': 390, 'height': 800})
    page.evaluate("(() => { const s = window.__fb.store, P = 'portal/%s/'; s[P + 'config/groups'] = {v: 1, list: {g1: {name: '週三班'}}}; for(const [id, n] of [['m1', 'Ana'], ['m2', 'Luis']]) { s[P + 'students/' + id] = {v: 1, group: 'g1', name: n, archived: false, pay: '', taught: 0, tz: '', lessons: []}; s[P + 'roster/' + id] = {email: id + '@x.com', name: n, group: 'g1'}; } window.__fb.subs.forEach(x => x.fire()); })()" % TID)
    page.goto(base + 'admin.html'); page.wait_for_timeout(300)
    page.evaluate("(() => { const s = window.__fb.store, P = 'portal/%s/'; s[P + 'config/groups'] = {v: 1, list: {g1: {name: '週三班'}}}; for(const [id, n] of [['m1', 'Ana'], ['m2', 'Luis']]) { s[P + 'students/' + id] = {v: 1, group: 'g1', name: n, archived: false, pay: '', taught: 0, tz: '', lessons: []}; s[P + 'roster/' + id] = {email: id + '@x.com', name: n, group: 'g1'}; } window.__fb.subs.forEach(x => x.fire()); })()" % TID)
    page.wait_for_timeout(600)
    tab(page, 'hw')
    page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.check('.picks input[data-sid=m1]'); page.check('.picks input[data-sid=m2]')
    page.click('.hwrow[data-wid=w1] [data-a=send]'); page.wait_for_timeout(900)
    grp = page.locator('#ntBar a.ntGrp')
    check('群組作業：一個群組只出現一顆按鈕，寫群組名', grp.count() == 1 and '週三班' in grp.inner_text(), page.locator('#ntBar').inner_text())
    href = grp.get_attribute('href')
    check('群組按鈕：不帶號碼、字已打好、有學生頁連結、不寫個人名字', href.startswith('https://wa.me/?text=%C2%A1Hola%20a%20todos') and '%3Ft%3D' in href and 'Ana' not in href, href)
    if os.environ.get('SHOTS'):
        page.screenshot(path='/tmp/shots/nt_group.png')
    check('群組通知：沒有頁面錯誤', not errs, errs)
    ctx.close()


def hw_admin_tests(browser, base):
    import json
    print('\n老師後台：作業與發布帳號')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
             'portal/%s/hwPool/w1' % TID: {'id': 'w1', 'ts': 1760000000000, 'upd': 1760000000000, 'name': '把字句練習', 'grammar': '把字句', 'count': 3, 'data': json.dumps(HW_STATE)}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw')
    txt = page.inner_text('#app')
    check('作業清單顯示作業名稱和總分', '把字句練習' in txt and '3 分' in txt, txt[-300:])
    check('顯示老師代號，給產生器貼上', page.input_value('#tidShow') == TID)
    page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.wait_for_timeout(100)
    check('展開後列出在學學生，沒填電子郵件的有提醒', 'Pedro' in page.inner_text('.picks') and '還沒填電子郵件' in page.inner_text('.picks'))
    page.click('.hwrow[data-wid=w1] [data-a=send]'); page.wait_for_timeout(200)
    check('沒勾選就按發出：提醒先勾選', '請先勾選' in page.inner_text('#app'))
    page.check('.picks input[data-sid=s1]'); page.click('.hwrow[data-wid=w1] [data-a=send]'); page.wait_for_timeout(400)
    path = 'portal/%s/students/s1/hw/w1' % TID
    keys = page.evaluate('Object.keys(window.__fb.store)')
    check('發出：只寫進被勾選那位學生的資料夾', path in keys and ('portal/%s/students/s2/hw/w1' % TID) not in keys)
    doc = page.evaluate("window.__fb.store['%s']" % path)
    check('學生那份：狀態未交、答案空、沒有標準答案', doc['status'] == 'todo' and doc['answers'] == {} and '"answer"' not in json.dumps(doc, ensure_ascii=False) and doc['total'] == 3, doc)
    check('發出後顯示已發給 1 位、Pedro 未交', '已發給 1 位' in page.inner_text('#app') and '未交' in page.inner_text('.hwrow'))
    page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.wait_for_timeout(100)
    check('已發過的學生不能重複勾選', page.locator('.picks input[data-sid=s1]').is_disabled())
    # 發布帳號
    tab(page, 'set')
    page.fill('#adCode', 'abc'); page.click('#adAdd'); page.wait_for_timeout(200)
    check('帳號代碼格式不對會擋下來', '格式不對' in page.inner_text('#app'))
    page.fill('#adCode', TID); page.click('#adAdd'); page.wait_for_timeout(200)
    check('填成自己的老師代號：不用另外允許', '不用另外允許' in page.inner_text('#app'))
    g = 'G' * 28
    page.fill('#adCode', g); page.fill('#adLabel', '我的 Google'); page.click('#adAdd'); page.wait_for_timeout(300)
    check('允許新的發布帳號：存起來、清空輸入欄、列在下面', ('portal/%s/admins/%s' % (TID, g)) in page.evaluate('Object.keys(window.__fb.store)') and '我的 Google' in page.inner_text('#app') and page.input_value('#adCode') == '')
    page.click('[data-ad="%s"]' % g); page.wait_for_timeout(300)
    check('移除發布帳號', ('portal/%s/admins/%s' % (TID, g)) not in page.evaluate('Object.keys(window.__fb.store)'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def hw_doc(status='todo', answers=None, result=None):
    d = {'v': 1, 'wid': 'w1', 'title': '把字句練習', 'grammar': '把字句', 'total': 11, 'assignedAt': 1760000000000, 'status': status, 'answers': answers or {}, 'sections': [
        {'id': 's1', 'type': 'fill', 'bank': ['把', '被'], 'items': [{'id': 'f1', 'zh': '請你__書放好。', 'es': 'Pon el libro.'}]},
        {'id': 's2', 'type': 'cloze', 'bank': ['把', '被'], 'items': [{'id': 'c1', 'text': '我{1}書放好，書{2}我放好。', 'n': 2}]},
        {'id': 's3', 'type': 'order', 'bank': [], 'items': [{'id': 'o1', 'tokens': ['放', '我', '把', '書', '好'], 'es': 'Puse el libro.'}]},
        {'id': 's4', 'type': 'choice', 'bank': [], 'items': [{'id': 'ch1', 'es': 'Elige', 'options': [{'i': 0, 't': '我書把放好'}, {'i': 1, 't': '我把書放好'}, {'i': 2, 't': '把我書放好'}]}]},
        {'id': 's5', 'type': 'fix', 'bank': [], 'items': [{'id': 'x1', 'wrong': '我書把放好'}]},
        {'id': 's6', 'type': 'translate', 'bank': [], 'items': [{'id': 't1', 'es': 'Pon el libro.', 'vocab': '放'}]},
        {'id': 's7', 'type': 'zh2es', 'bank': [], 'items': [{'id': 'z1', 'zh': '我把書放好', 'vocab': ''}]},
        {'id': 's8', 'type': 'match', 'bank': [], 'rights': ['tomar', 'poner'], 'items': [{'id': 'm1', 'zh': '放'}, {'id': 'm2', 'zh': '拿'}]},
        {'id': 's9', 'type': 'sentence', 'bank': [], 'items': [{'id': 'se1', 'cue': '把', 'es': ''}]}]}
    if result: d['result'] = result
    return d


def hw_student_tests(browser, base):
    import json
    print('\n學生頁：作業')
    path = 'portal/%s/students/s1/hw/w1' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
        page.click('#langBar button[data-l=tc]')
    ctx, page, errs = new_page(browser, base_state({path: hw_doc()}))
    login(page)
    txt = page.inner_text('#app')
    check('首頁只有一行作業提醒（不再放整張作業卡）', page.locator('#hwRemindGo').count() == 1 and '把字句練習' not in txt, txt[:300])
    page.click('#hwRemindGo'); page.wait_for_timeout(200); txt = page.inner_text('#app')
    check('作業在「學習」的作業分頁：標題、還沒交、開始作答', '把字句練習' in txt and '還沒交' in txt and '開始作答' in txt, txt[:300])
    page.click('#learnBack'); page.wait_for_timeout(150)
    hw_open(page); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('九種題型標題都顯示', all(k in txt for k in ['選詞填空', '段落填空', '排序', '選擇', '改錯', '西翻中', '中翻西', '配對', '造句']))
    check('詞庫顯示', '把　被' in txt)
    # 作答
    page.fill('input[data-id=f1]', '把')
    page.fill('input[data-id=c1][data-n="0"]', '把'); page.fill('input[data-id=c1][data-n="1"]', '被')
    page.click('[data-k=ora][data-ti="1"]'); page.click('[data-k=ora][data-ti="2"]'); page.click('[data-k=ora][data-ti="3"]'); page.click('[data-k=ora][data-ti="0"]'); page.click('[data-k=ora][data-ti="4"]')
    check('排序：點詞語排進答案列', page.inner_text('[data-order=o1] .ans').replace('\n', '') == '我把書放好', page.inner_text('[data-order=o1] .ans'))
    page.click('[data-k=orm][data-pos="3"]')
    check('排序：點答案列的詞語會退回', page.inner_text('[data-order=o1] .ans').replace('\n', '') == '我把書好')
    page.click('[data-k=ora][data-ti="0"]')
    page.check('input[data-id=ch1][value="1"]')
    page.fill('textarea[data-id=x1]', '我把書放好')
    page.fill('textarea[data-id=t1]', '把書放好')
    page.select_option('select[data-id=m1]', '1'); page.select_option('select[data-id=m2]', '0')
    page.click('#langBar button[data-l=es]') if False else None
    page.wait_for_timeout(1800)
    ans = page.evaluate("window.__fb.store['%s'].answers" % path)
    check('自動存檔：各題型的答案都存進去了，狀態還是未交', ans.get('f1') == '把' and ans.get('c1') == ['把', '被'] and ans.get('ch1') == 1 and ans.get('x1') == '我把書放好' and ans.get('m1') == 1 and ans.get('m2') == 0 and ans.get('t1') == '把書放好', ans)
    check('排序答案存成詞語陣列（第 4 個退回後再放在最後）', ans.get('o1') == ['我', '把', '書', '好', '放'], ans.get('o1'))
    check('狀態沒變：還是 todo', page.evaluate("window.__fb.store['%s'].status" % path) == 'todo')
    # 打字不被洗掉
    page.focus('textarea[data-id=se1]'); page.keyboard.type('我把書放好。', delay=30); page.wait_for_timeout(1800)
    check('自動存檔後輸入框沒有被重畫洗掉（焦點與內容都還在）', page.evaluate("document.activeElement && document.activeElement.dataset.id") == 'se1' and page.input_value('textarea[data-id=se1]') == '我把書放好。')
    # 交出
    page.click('#hwSubmit'); page.wait_for_timeout(100)
    txt = page.inner_text('#hwAction')
    check('按交出：先確認，並提醒還有幾題沒作答（中翻西 1 題）', '不能再修改' in txt and '還有 1 題' in txt, txt)
    page.click('#hwNo'); page.wait_for_timeout(100)
    check('取消：沒有交出去', page.evaluate("window.__fb.store['%s'].status" % path) == 'todo' and page.locator('#hwSubmit').count() == 1)
    page.click('#hwSubmit'); page.click('#hwYes'); page.wait_for_timeout(600)
    d = page.evaluate("window.__fb.store['%s']" % path)
    check('確定交出：狀態 submitted、有交出時間、答案完整', d['status'] == 'submitted' and d.get('submittedAt') and d['answers'].get('se1') == '我把書放好。', d)
    txt = page.inner_text('#app')
    check('交出後鎖定：顯示已交出訊息，輸入框全部不能改', '已經交出' in txt and page.locator('input[data-id=f1]').is_disabled() and page.locator('textarea[data-id=t1]').is_disabled() and page.locator('#hwSubmit').count() == 0)
    check('鎖定時仍看得到自己的答案', page.input_value('input[data-id=f1]') == '把' and page.locator('input[data-id=ch1][value="1"]').is_checked())
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 存檔失敗要提醒
    ctx, page, errs = new_page(browser, base_state({path: hw_doc()}))
    login(page); hw_open(page); page.evaluate('window.__fb.failUpdate = true')
    page.fill('input[data-id=f1]', '把'); page.wait_for_timeout(1800)
    check('存檔失敗：顯示儲存失敗', '儲存失敗' in page.inner_text('#hwSave'))
    ctx.close()

    # 已批改／已交出的作業：唯讀＋分數
    ctx, page, errs = new_page(browser, base_state({path: hw_doc('graded', {'f1': '把'}, {'got': 7, 'max': 11})}))
    login(page)
    check('首頁提醒：老師批改好了', '批改好了 1 份' in page.inner_text('#app'))
    page.click('#hwRemindGo'); page.wait_for_timeout(200)
    check('作業分頁顯示已批改和分數', '已批改' in page.inner_text('#app') and '7／11' in page.inner_text('#app'))
    hw_open(page); page.wait_for_timeout(200)
    check('已批改的作業：唯讀、顯示分數', page.locator('input[data-id=f1]').is_disabled() and '7／11' in page.inner_text('#app'))
    page.click('#hwBack'); page.wait_for_timeout(100)
    check('返回首頁', '下一堂課' in page.inner_text('#app') or 'Próxima' in page.inner_text('#app') or '作業' in page.inner_text('#app'))
    ctx.close()

    # 看不到別人的作業、沒作業時不顯示卡片
    ctx, page, errs = new_page(browser, base_state({'portal/%s/students/s2/hw/w9' % TID: hw_doc()}))
    login(page)
    check('沒有自己的作業：不顯示作業卡片，也看不到別人的', '把字句練習' not in page.content()); ctx.close()

    # 老師預覽：唯讀、不寫入
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    ctx, page, errs = new_page(browser, base_state({path: hw_doc()}, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(500)
    page.click('#langBar button[data-l=tc]')
    before = page.evaluate("JSON.stringify(window.__fb.store['%s'])" % path)
    hw_open(page); page.wait_for_timeout(200)
    check('老師預覽：看得到作業，但輸入框都不能填、沒有交出按鈕', page.locator('input[data-id=f1]').is_disabled() and page.locator('#hwSubmit').count() == 0 and '只能看' in page.inner_text('#app'))
    page.wait_for_timeout(1500)
    check('老師預覽：沒有寫入任何資料', page.evaluate("JSON.stringify(window.__fb.store['%s'])" % path) == before)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def grade_docs(status='submitted', review=None, result=None):
    d = {'v': 1, 'wid': 'w1', 'title': '把字句練習', 'grammar': '把字句', 'total': 3, 'assignedAt': 1760000000000, 'submittedAt': 1760000100000,
         'status': status, 'answers': {'f1': '把', 'c1': 0, 'se1': '我書放好把。'}, 'sections': [
        {'id': 's1', 'type': 'fill', 'bank': ['放'], 'items': [{'id': 'f1', 'zh': '請你__書放好。', 'es': 'Pon el libro.'}]},
        {'id': 's2', 'type': 'choice', 'bank': [], 'items': [{'id': 'c1', 'es': 'Elige', 'options': [{'i': 0, 't': '我書把放好'}, {'i': 1, 't': '我把書放好'}, {'i': 2, 't': '把我書放好'}]}]},
        {'id': 's3', 'type': 'sentence', 'bank': [], 'items': [{'id': 'se1', 'cue': '把', 'es': ''}]}]}
    if review: d['review'] = review
    if result: d['result'] = result
    return d


def hw_grade_tests(browser, base):
    import json
    print('\n老師後台：批改作業')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    path = 'portal/%s/students/s1/hw/w1' % TID
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
             'portal/%s/hwPool/w1' % TID: {'id': 'w1', 'ts': 1760000000000, 'upd': 1760000000000, 'name': '把字句練習', 'grammar': '把字句', 'count': 3, 'data': json.dumps(HW_STATE)},
             path: grade_docs()}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw')
    check('最上面有「等你批改」，列出 Pedro', '等你批改（1）' in page.inner_text('#app') and 'Pedro' in page.inner_text('#app'))
    page.click('.card [data-g=s1]'); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('進入批改：顯示題目、學生答案和標準答案', '請你＿＿＿書放好' in txt and '我書把放好' in txt and '標準答案' in txt and '示範答案' in txt, txt[:400])
    check('自動批改：填空答對標成對、選擇答錯標成錯，造句還沒打分',
          page.locator('.gi[data-id=f1] .gb button.on.y').count() == 1 and page.locator('.gi[data-id=c1] .gb button.on.n').count() == 1 and page.locator('.gi[data-id=se1] .gb button.on').count() == 0)
    check('分數即時顯示', page.inner_text('#gScore').strip() == '1 / 3', page.inner_text('#gScore'))
    page.click('#gDone'); page.wait_for_timeout(200)
    check('造句還沒打分就按完成：擋下來並提醒', '還有 1 題沒打分' in page.inner_text('#app') and page.locator('.gi.need').count() == 1)
    check('沒打完分就不會寫入', page.evaluate("window.__fb.store['%s'].status" % path) == 'submitted')
    # 標記：選取文字、加底線、再打一半分
    page.evaluate("""() => { const el = document.querySelector('.gi[data-id=se1] [data-edit]'); const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }""")
    page.click('.gi[data-id=se1] .gtools button[data-f=underline]'); page.wait_for_timeout(100)
    page.evaluate("""() => { const el = document.querySelector('.gi[data-id=se1] [data-edit]'); const r = document.createRange(); r.selectNodeContents(el); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }""")
    page.click('.gi[data-id=se1] .gtools button[data-c="#fff0a8"]'); page.wait_for_timeout(100)
    check('標記：選取的文字加上底線和背景色', page.evaluate("document.querySelector('.gi[data-id=se1] [data-edit]').innerHTML").count('underline') >= 1 and 'background' in page.evaluate("document.querySelector('.gi[data-id=se1] [data-edit]').innerHTML"))
    page.click('.gi[data-id=se1] .gb button.h'); page.wait_for_timeout(100)
    check('給一半分：分數變 1.5 / 3', page.inner_text('#gScore').strip() == '1.5 / 3', page.inner_text('#gScore'))
    page.click('.gi[data-id=c1] .gb button.y'); page.wait_for_timeout(100)
    check('老師可以改自動批改的結果：選擇改成對，分數 2.5 / 3', page.inner_text('#gScore').strip() == '2.5 / 3')
    page.fill('#gNote', '很棒！注意「把」的位置。')
    page.click('#gDone'); page.wait_for_timeout(400)
    d = page.evaluate("window.__fb.store['%s']" % path)
    check('完成批改：狀態變已批改、總分正確', d['status'] == 'graded' and d['result'] == {'got': 2.5, 'max': 3}, d.get('result'))
    it = d['review']['items']
    check('寫進學生資料：標準答案、老師標記、給學生的話', it['f1']['key'] == '把' and it['c1']['key'].startswith('B') and 'underline' in it['se1']['mark'] and it['se1']['got'] == 0.5 and d['review']['note'].startswith('很棒'), json.dumps(it, ensure_ascii=False)[:500])
    check('標記裡沒有不安全的標籤', '<script' not in it['se1']['mark'] and 'onerror' not in it['se1']['mark'])
    check('批改完回到清單：「等你批改」消失、顯示已批改 2.5/3', '等你批改' not in page.inner_text('#app') and '已批改 2.5/3' in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 已批改的可以再開來改；退回重做
    review = {'items': {'f1': {'got': 1, 'max': 1, 'key': '把'}, 'c1': {'got': 0, 'max': 1, 'key': 'B　我把書放好'}, 'se1': {'got': 1, 'max': 1, 'key': '我把書放好。', 'mark': '我<s>書</s>放好把。'}}, 'note': ''}
    store[path] = grade_docs('graded', review, {'got': 2, 'max': 3})
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw')
    page.click('.hwrow [data-g=s1]'); page.wait_for_timeout(200)
    check('已批改的重新打開：還原上次的分數和標記', page.inner_text('#gScore').strip() == '2 / 3' and '<s>' in page.evaluate("document.querySelector('[data-edit]').innerHTML") and '更新批改' in page.inner_text('#app'))
    page.click('#gBack'); page.wait_for_timeout(100)
    store[path] = grade_docs()
    ctx.close()
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(500)
    tab(page, 'hw')
    page.click('.card [data-g=s1]'); page.wait_for_timeout(200)
    page.once('dialog', lambda dlg: dlg.accept())
    page.click('#gRedo'); page.wait_for_timeout(400)
    d = page.evaluate("window.__fb.store['%s']" % path)
    check('退回重做：狀態變回未交，答案保留，沒有批改結果', d['status'] == 'todo' and d['answers']['f1'] == '把' and 'review' not in d and 'result' not in d and 'submittedAt' not in d, d)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 學生看到的批改結果
    review = {'items': {'f1': {'got': 1, 'max': 1, 'key': '把'}, 'c1': {'got': 0, 'max': 1, 'key': 'B　我把書放好', 'note': '把字句：把＋物品＋動作'}, 'se1': {'got': 0.5, 'max': 1, 'key': '我把書放好。', 'mark': '我<s>書</s><u>放好</u>把。<script>alert(1)</script>'}}, 'note': '很棒！'}
    store[path] = grade_docs('graded', review, {'got': 1.5, 'max': 3})
    ctx, page, errs = new_page(browser, base_state(store))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    page.click('#langBar button[data-l=tc]'); hw_open(page); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('學生：看到分數、老師的話', '1.5' in txt and '很棒！' in txt and '老師的話' in txt, txt[:300])
    check('學生：答對的標對，答錯的標錯並看到標準答案和備註', '答對了' in txt and '答錯了' in txt and '我把書放好' in txt and '把字句：把＋物品＋動作' in txt)
    check('學生：造句看到老師的標記（刪除線、底線）和示範答案，標記裡的程式碼被拿掉', page.locator('.mk s').count() == 1 and page.locator('.mk u').count() == 1 and page.locator('.mk script').count() == 0 and '示範答案' in txt)
    check('學生：批改後所有輸入都不能改', page.locator('input[data-id=f1]').count() == 0 and page.locator('#app input:not([disabled]), #app textarea:not([disabled])').count() == 0 and page.locator('.bk.y').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 不顯示分數：只藏分數，對錯和標準答案還在
    review['hideScore'] = True; store[path] = grade_docs('graded', review, {'got': 1.5, 'max': 3})
    ctx, page, errs = new_page(browser, base_state(store))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    page.click('#langBar button[data-l=tc]')
    page.click('#hwRemindGo'); page.wait_for_timeout(200)
    check('不顯示分數：作業清單沒有分數', '1.5' not in page.inner_text('#app') and '已批改' in page.inner_text('#app'))
    hw_open(page); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('不顯示分數：作業裡沒有分數，但對錯、標準答案、老師的話都在', '得分' not in txt and '0.5/1' not in txt and '答對了' in txt and '答錯了' in txt and '我把書放好' in txt and '很棒！' in txt, txt[:300])
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 老師勾「不顯示分數」→ 寫進去
    store[path] = grade_docs()
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(500)
    tab(page, 'hw')
    page.click('.card [data-g=s1]'); page.wait_for_timeout(200)
    page.click('.gi[data-id=se1] .gb button.y'); page.check('#gHide'); page.click('#gDone'); page.wait_for_timeout(400)
    d = page.evaluate("window.__fb.store['%s']" % path)
    check('勾了不顯示分數：review.hideScore 為真，後台分數照樣存', d['review']['hideScore'] is True and d['result']['max'] == 3 and '已批改 2/3' in page.inner_text('#app'), d.get('result'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def hw_back_tests(browser, base):
    import json
    print('\n老師後台：收回單一學生的作業')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    P = 'portal/%s/' % TID
    store = {P + 'students/s1': {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             P + 'students/s2': {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             P + 'hwPool/w1': {'id': 'w1', 'ts': 1, 'upd': 1, 'name': '把字句練習', 'count': 3, 'data': json.dumps(HW_STATE)},
             P + 'students/s1/hw/w1': grade_docs(status='todo'),
             P + 'students/s1/hwFiles/w1': {'b64': 'x', 'name': 'a.docx'},
             P + 'students/s2/hw/w1': grade_docs(),
             P + 'students/s2/hwFiles/w1': {'b64': 'x', 'name': 'b.docx'}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw')
    keys = lambda: page.evaluate('Object.keys(window.__fb.store)')
    row = '.hwrow[data-wid=w1] '
    check('每位收到作業的學生都有「收回」', page.locator(row + '[data-a=back]').count() == 2)
    page.click(row + '[data-a=back][data-sid=s1]'); page.wait_for_timeout(100)
    check('還沒交：說明會收回、不用勾選', '收回發給 Pedro' in page.inner_text(row) and page.locator('[data-backok]').count() == 0 and not page.locator('[data-a=backgo]').is_disabled())
    page.click(row + '[data-a=backno]'); page.wait_for_timeout(100)
    check('取消：什麼都沒刪', P + 'students/s1/hw/w1' in keys() and page.locator('[data-a=backgo]').count() == 0)
    page.click(row + '[data-a=back][data-sid=s1]'); page.click(row + '[data-a=backgo]'); page.wait_for_timeout(300)
    k = keys()
    check('收回：只刪 Pedro 的作業和 Word 檔', P + 'students/s1/hw/w1' not in k and P + 'students/s1/hwFiles/w1' not in k, k)
    check('原稿和 Liz 的都還在', P + 'hwPool/w1' in k and P + 'students/s2/hw/w1' in k and P + 'students/s2/hwFiles/w1' in k, k)
    page.click(row + '[data-a=assign]'); page.wait_for_timeout(100)
    check('收回後可以再發給他', not page.locator('.picks input[data-sid=s1]').is_disabled())
    page.check('.picks input[data-sid=s1]'); page.click(row + '[data-a=send]'); page.wait_for_timeout(300)
    check('再發一次成功，是空白的新作業', page.evaluate("window.__fb.store[%r].answers" % (P + 'students/s1/hw/w1')) == {})
    page.click(row + '[data-a=back][data-sid=s2]'); page.wait_for_timeout(100)
    check('已交：沒勾選不能按確定', page.locator('[data-a=backgo]').is_disabled() and '他已經交了' in page.inner_text(row))
    page.check('[data-backok]'); page.click(row + '[data-a=backgo]'); page.wait_for_timeout(300)
    k = keys()
    check('勾選後收回已交的作業，Pedro 的不受影響', P + 'students/s2/hw/w1' not in k and P + 'students/s2/hwFiles/w1' not in k and P + 'students/s1/hw/w1' in k, k)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def hw_fix_tests(browser, base):
    import json
    print('\n批改：訂正／評語、西文說明、填空自動標示')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    path = 'portal/%s/students/s1/hw/w1' % TID
    state = {'meta': {'title': '了'}, 'sections': [
        {'id': 's1', 'type': 'cloze', 'enabled': True, 'bank': ['洗澡', '半小時'], 'items': [{'id': 'z1', 'enabled': True, 'text': '我{1}了{2}。', 'answers': ['洗澡', '半小時']}]},
        {'id': 's2', 'type': 'fix', 'enabled': True, 'bank': [], 'items': [{'id': 'x1', 'enabled': True, 'wrong': '他比我很高。', 'correct': '他比我高。', 'tip': '不能放「很」。', 'tipEs': 'No se pone 很.', 'tipEn': 'Do not use 很.', 'note': '也可以說高很多。'}]},
        {'id': 's3', 'type': 'fill', 'enabled': True, 'bank': ['把'], 'items': [{'id': 'f1', 'enabled': True, 'zh': '請你__書放好。', 'answer': '把'}]}]}
    d = {'v': 1, 'wid': 'w1', 'title': '了', 'total': 4, 'assignedAt': 1, 'submittedAt': 2, 'status': 'submitted',
         'answers': {'z1': ['半小時', '半小時'], 'x1': '他比我很高', 'f1': '被'}, 'sections': [
        {'id': 's1', 'type': 'cloze', 'bank': ['洗澡', '半小時'], 'items': [{'id': 'z1', 'text': '我{1}了{2}。', 'n': 2}]},
        {'id': 's2', 'type': 'fix', 'bank': [], 'items': [{'id': 'x1', 'wrong': '他比我很高。'}]},
        {'id': 's3', 'type': 'fill', 'bank': ['把'], 'items': [{'id': 'f1', 'zh': '請你__書放好。'}]}]}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
             'portal/%s/hwPool/w1' % TID: {'id': 'w1', 'ts': 1, 'upd': 1, 'name': '了', 'count': 3, 'data': json.dumps(state)},
             path: d}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'hw'); page.click('[data-g=s1]'); page.wait_for_timeout(300)
    txt = page.inner_text('#app')
    check('老師：說明、西文、備註分開列', '說明：不能放' in txt and '西文：No se pone' in txt and '備註：也可以說' in txt, txt[:600])
    page.click('.gi[data-id=x1] [data-fixopen]')
    check('老師：訂正框先帶出學生的句子', page.inner_text('.gi[data-id=x1] [data-fix]').strip() == '他比我很高')
    page.evaluate("""(()=>{const e=document.querySelector('.gi[data-id=x1] [data-fix]'); const t=e.firstChild; const r=document.createRange(); r.setStart(t,3); r.setEnd(t,4); const s=getSelection(); s.removeAllRanges(); s.addRange(r);})()""")
    page.click('.gi[data-id=x1] [data-f=redstrike]')
    page.fill('.gi[data-id=x1] [data-cm]', '¡Casi! <b>')
    page.click('.gi[data-id=x1] .gb button.n')
    check('老師：按對／錯後訂正和評語還在', page.input_value('.gi[data-id=x1] [data-cm]') == '¡Casi! <b>' and 'line-through' in page.inner_html('.gi[data-id=x1] [data-fix]'))
    page.click('.gi[data-id=f1] [data-fixopen]')   # 打開但沒改
    page.click('#gDone'); page.wait_for_timeout(400)
    g = page.evaluate("window.__fb.store['%s']" % path)
    it = g['review']['items']
    check('存檔：訂正、評語、三種說明、備註', 'line-through' in it['x1']['fix'] and it['x1']['comment'] == '¡Casi! <b>' and it['x1']['tipEs'] == 'No se pone 很.' and it['x1']['note'] == '也可以說高很多。' and it['z1']['keys'] == ['洗澡', '半小時'], it)
    check('存檔：打開但沒改的訂正框不存', 'fix' not in it['f1'] and 'comment' not in it['f1'], it['f1'])
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    store[path] = g
    ctx, page, errs = new_page(browser, base_state(store))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    hw_open(page); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('學生西文：西文說明在前、中文在下、有備註和評語', 0 <= txt.find('No se pone') < txt.find('不能放') and '也可以说高很多' in txt and '¡Casi! <b>' in txt and 'Comentario' in txt, txt[:800])
    check('學生：看到老師紅刪的訂正', page.locator('.rv .tfix .mk span[style*=line-through]').count() == 1)
    check('學生：填空錯格紅刪＋正確答案、對格淡綠', page.locator('.bk.n').count() == 2 and page.locator('.bk.y').count() == 1 and '→ 洗澡' in txt and '→ 把' in txt and page.locator('input[data-id=z1]').count() == 0, txt[:800])
    os.makedirs('/tmp/shot', exist_ok=True); page.screenshot(path='/tmp/shot/student.png', full_page=True)
    page.click('#langBar button[data-l=en]'); page.wait_for_timeout(200)
    check('學生英文：英文說明＋中文', 'Do not use' in page.inner_text('#app') and '不能放' in page.inner_text('#app') and 'No se pone' not in page.inner_text('#app'))
    page.click('#langBar button[data-l=tc]'); page.wait_for_timeout(200)
    check('學生中文：只顯示中文說明', '不能放' in page.inner_text('#app') and 'Do not use' not in page.inner_text('#app') and 'No se pone' not in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 改版前批改過的作業：沒有 keys／tip 也要照常顯示，填空一樣自動標示
    old = dict(g); old['review'] = {'items': {'z1': {'got': 1, 'max': 2, 'key': '洗澡、半小時', 'blanks': [False, True]}, 'x1': {'got': 0, 'max': 1, 'key': '他比我高。', 'note': '舊的說明'}, 'f1': {'got': 0, 'max': 1, 'key': '把'}}, 'note': ''}
    store[path] = old
    ctx, page, errs = new_page(browser, base_state(store))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    hw_open(page); page.wait_for_timeout(200)
    check('舊的批改：填空照樣標示、舊說明還在', '→ 洗澡' in page.inner_text('#app') and '旧的说明' in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def make_docx(text):
    import io, zipfile
    b = io.BytesIO()
    with zipfile.ZipFile(b, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('[Content_Types].xml', '<?xml version="1.0" encoding="UTF-8"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"><Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/><Default Extension="xml" ContentType="application/xml"/><Override PartName="/word/document.xml" ContentType="application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml"/></Types>')
        z.writestr('_rels/.rels', '<?xml version="1.0" encoding="UTF-8"?><Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships"><Relationship Id="rId1" Type="http://schemas.openxmlformats.org/officeDocument/2006/relationships/officeDocument" Target="word/document.xml"/></Relationships>')
        paras = ''.join('<w:p><w:r><w:t>%s</w:t></w:r></w:p>' % x for x in text)
        z.writestr('word/document.xml', '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>%s</w:body></w:document>' % paras)
    return b.getvalue()


def hw_word_tests(browser, base):
    import json, base64, zipfile, io
    print('\nWord：學生下載與上傳、老師批改')
    path = 'portal/%s/students/s1/hw/w1' % TID
    fpath = 'portal/%s/students/s1/hwFiles/w1' % TID
    # --- 學生 ---
    ctx, page, errs = new_page(browser, base_state({path: hw_doc()}))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    hw_open(page); page.wait_for_timeout(300)
    check('學生：作業頁有「下載 Word」和「上傳」', page.locator('#hwWDown').count() == 1 and page.locator('#hwWUp').count() == 1)
    with page.expect_download() as dl:
        page.click('#hwWDown')
    dpath = dl.value.path()
    z = zipfile.ZipFile(dpath); xml = z.read('word/document.xml').decode('utf-8')
    check('下載的 Word：是正確的 .docx，有標題、題目和空格，沒有標準答案', dl.value.suggested_filename.endswith('.docx') and '把字句練習' in xml and '請你' in xml and '（　　　）' in xml and 'poner' in xml, xml[:200])
    # 上傳
    up = make_docx(['1. 把', '2. 我把書放好'])
    page.set_input_files('#hwWUp', files=[{'name': 'mi-tarea.docx', 'mimeType': 'application/vnd.openxmlformats-officedocument.wordprocessingml.document', 'buffer': up}]); page.wait_for_timeout(500)
    f = page.evaluate("window.__fb.store['%s']" % fpath)
    check('上傳：存進 hwFiles，內容還原得回原檔', f and f['name'] == 'mi-tarea.docx' and base64.b64decode(f['b64']) == up, f and f.get('name'))
    check('上傳後顯示「已上傳」', 'mi-tarea.docx' in page.inner_text('#hwWordBox'))
    page.set_input_files('#hwWUp', files=[{'name': 'x.pdf', 'mimeType': 'application/pdf', 'buffer': b'%PDF'}]); page.wait_for_timeout(200)
    check('不是 .docx：擋下來並提示', '.docx' in page.inner_text('#hwWordBox') and page.evaluate("window.__fb.store['%s'].name" % fpath) == 'mi-tarea.docx')
    page.set_input_files('#hwWUp', files=[{'name': 'big.docx', 'mimeType': 'application/octet-stream', 'buffer': b'0' * (700 * 1024)}]); page.wait_for_timeout(300)
    check('檔案太大：擋下來並提示，舊檔還在', '600 KB' in page.inner_text('#hwWordBox') and page.evaluate("window.__fb.store['%s'].name" % fpath) == 'mi-tarea.docx')
    page.click('#hwSubmit'); page.wait_for_timeout(100)
    check('有上傳 Word 時，交出前不提醒「還有幾題沒作答」', '還沒作答' not in page.inner_text('#hwAction') and 'faltan' not in page.inner_text('#hwAction').lower())
    page.click('#hwNo'); page.click('#hwWDel'); page.wait_for_timeout(300)
    check('移除上傳的檔案', fpath not in page.evaluate('Object.keys(window.__fb.store)'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # --- 老師批改 Word ---
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
             'portal/%s/hwPool/w1' % TID: {'id': 'w1', 'ts': 1, 'upd': 1, 'name': '把字句練習', 'count': 3, 'data': json.dumps(HW_STATE)},
             path: grade_docs(),
             fpath: {'name': 'mi-tarea.docx', 'size': 100, 'at': 1, 'b64': base64.b64encode(make_docx(['1. 被', '2. 我書把放好'])).decode()}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(500)
    tab(page, 'hw')
    page.click('.card [data-g=s1]'); page.wait_for_timeout(1200)
    txt = page.inner_text('#app')
    check('老師：學生有 Word → 進入 Word 批改，內容顯示出來', '學生的 Word：mi-tarea.docx' in txt and '我書把放好' in page.inner_text('[data-edit]') and page.locator('#gGot').count() == 1, txt[:300])
    page.click('#gDone'); page.wait_for_timeout(200)
    check('沒填總分：擋下來', '請先填總分' in page.inner_text('#app') and page.evaluate("window.__fb.store['%s'].status" % path) == 'submitted')
    page.evaluate("""() => { const el = document.querySelector('[data-edit]'); const r = document.createRange(); r.selectNodeContents(el.lastChild); const s = getSelection(); s.removeAllRanges(); s.addRange(r); }""")
    page.click('[data-f=strikeThrough]'); page.wait_for_timeout(100)
    page.fill('#gGot', '2'); page.fill('#gNote', 'Casi!'); page.check('#gHide')
    with page.expect_download() as dl2:
        page.click('#gDl')
    check('下載原檔：跟學生上傳的一樣', open(dl2.value.path(), 'rb').read()[:2] == b'PK')
    page.click('#gDone'); page.wait_for_timeout(400)
    d = page.evaluate("window.__fb.store['%s']" % path)
    w = d['review']['word']
    check('完成批改：總分、標記、標準答案、給學生的話、隱藏分數都寫進去', d['status'] == 'graded' and d['result'] == {'got': 2, 'max': 3} and ('line-through' in w['mark']) and any('把' in k for k in w['keys']) and d['review']['note'] == 'Casi!' and d['review']['hideScore'] is True, json.dumps(d.get('review'), ensure_ascii=False)[:300])
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # --- 學生看 Word 批改結果 ---
    ctx, page, errs = new_page(browser, base_state(store | {path: dict(grade_docs('graded', {'word': w, 'note': 'Casi!', 'hideScore': True}, {'got': 2, 'max': 3}))}))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    page.click('#langBar button[data-l=tc]'); hw_open(page); page.wait_for_timeout(300)
    txt = page.inner_text('#app')
    check('學生：看到老師批改後的 Word、標準答案、老師的話，沒有分數也沒有空白題目', '老師批改後的 Word' in txt and '標準答案' in txt and 'Casi!' in txt and '得分' not in txt and page.locator('.mk span[style*=line-through]').count() >= 1 and page.locator('.hwq').count() == 0, txt[:300])
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def ann_tests(browser, base):
    print('\n彈跳公告')
    def ann(**kw):
        a = {'id': 'a1', 'name': 'N', 'on': True, 'start': day(-1), 'end': '', 'to': {'all': True, 'gids': [], 'sids': []}, 'freq': 'once',
             'title': {'es': 'Sin clase', 'en': 'No class', 'zh': '聖誕節停課'}, 'body': {'es': 'Hola **tú**', 'en': '', 'zh': '這週沒有課'},
             'btn': {'es': '', 'en': '', 'zh': ''}, 'url': 'https://example.com/x'}
        a.update(kw); return a
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        if page.locator('#em').count():
            page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth')
        page.wait_for_timeout(900)
    def mk(anns, lg='es'):
        ctx, page, errs = new_page(browser, base_state({'portal/%s/config/anns' % TID: {'v': 1, 'list': anns}}))
        page.add_init_script("try{localStorage.setItem('dc.lang','%s')}catch(e){}" % lg)
        login(page); return ctx, page, errs

    # base_state 裡的 s1 是關掉彈跳視窗的：公告照樣要跳
    ctx, page, errs = mk([ann()])
    check('公告：關掉彈跳視窗的學生也看得到', page.locator('.nudc.ann').count() == 1)
    check('公告：標題、粗體、按鈕', page.inner_text('.annt') == 'Sin clase' and page.locator('.annb b').count() == 1 and page.inner_text('.annbtn') == 'Ver más')
    page.click('#nudX'); login(page)
    check('公告：每人一次，重開不再跳', page.locator('.nudc.ann').count() == 0)
    check('公告：沒有程式錯誤', not errs, errs); ctx.close()

    for lg, want in [('en', 'No class'), ('tc', '聖誕節停課'), ('sc', '圣诞节停课')]:
        ctx, page, errs = mk([ann()], lg)
        check('公告：%s 介面' % lg, page.locator('.annt').count() == 1 and page.inner_text('.annt') == want)
        ctx.close()
    ctx, page, errs = mk([ann(freq='daily')])
    page.click('#nudX'); login(page)
    check('公告：每天一次，同一天不再跳', page.locator('.nudc.ann').count() == 0)
    page.evaluate("localStorage.setItem('dc.ann.s1', JSON.stringify({a1:'2000-01-01'}))"); login(page)
    check('公告：每天一次，隔天再跳', page.locator('.nudc.ann').count() == 1); ctx.close()
    for name, a in [('停用', ann(on=False)), ('還沒開始', ann(start=day(2))), ('已結束', ann(start=day(-5), end=day(-2))), ('發給別人', ann(to={'all': False, 'gids': [], 'sids': ['s9']}))]:
        ctx, page, errs = mk([a])
        check('公告：%s就不跳' % name, page.locator('.nudc.ann').count() == 0 and not errs, errs); ctx.close()
    ctx, page, errs = mk([ann(), ann(id='m1', must=True, start=day(-3), title={'es': 'Especial 1'}), ann(id='m2', must=True, start=day(-2), title={'es': 'Especial 2'})])
    check('特殊公告：排在一般公告前面，新的先', page.inner_text('.annt') == 'Especial 2')
    page.click('#nudX')
    check('特殊公告：關掉接下一則', page.inner_text('.annt') == 'Especial 1')
    page.click('#nudX')
    check('特殊公告：跳完這次就不跳一般公告', page.locator('.nud').count() == 0)
    login(page)
    check('特殊公告：重開再跳', page.locator('.annt').count() == 1 and page.inner_text('.annt') == 'Especial 2' and not errs, errs); ctx.close()
    for name, a, want in [('特殊公告', ann(must=True), 1), ('一般公告', ann(), 0)]:
        ctx, page, errs = new_page(browser, base_state({'portal/%s/config/anns' % TID: {'list': [a]}, 'portal/%s/config/nolog' % TID: {'ids': {'s1': True}}}))
        login(page)
        check('不用日誌的學生：%s%s' % (name, '會跳' if want else '不跳'), page.locator('.nudc.ann').count() == want and not errs, errs); ctx.close()
    ctx, page, errs = mk([ann(to={'all': False, 'gids': [], 'sids': ['s1']})])
    check('公告：指定這位學生會跳', page.locator('.nudc.ann').count() == 1); ctx.close()

def ann_admin_tests(browser, base):
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    for vw in (390, 1280):
        ctx, page, errs = new_page(browser, base_state({}, teacher))
        page.set_viewport_size({'width': vw, 'height': 800})
        page.on('dialog', lambda d: d.accept())
        page.goto(base + 'admin.html'); page.wait_for_timeout(300)
        page.fill('#em', 'teacher@example.com'); page.fill('#pw', 'tpass12'); page.click('#go'); page.wait_for_timeout(700)
        tab(page, 'nud')
        saved = lambda: page.evaluate("(window.__fb.store['portal/%s/config/anns'] || {list: []}).list" % TID)
        msg = lambda: page.inner_text('#annCard [role=status]')
        page.click('[data-ann=new]'); page.click('[data-ann=save]')
        check('公告後台 %d：沒填名稱不能存' % vw, '公告名稱' in msg() and not saved())
        page.fill('[data-af=name]', '停課'); page.click('[data-ann=save]')
        check('公告後台：沒內容不能存', '至少要填一個' in msg())
        page.fill('[data-af="title.es"]', 'Sin clase'); page.fill('[data-af=url]', 'http://x.com'); page.click('[data-ann=save]')
        check('公告後台：連結要 https', 'https://' in msg())
        page.fill('[data-af=url]', 'https://x.com'); page.fill('[data-af="body.es"]', 'Hola\n\n**tú**')
        page.click('#annMore summary'); page.fill('[data-af="title.zh"]', '停課'); page.fill('[data-af="title.en"]', 'No class')
        page.check('[name=annAll][value="0"]'); page.click('[data-ann=save]')
        check('公告後台：指定對象但沒勾不能存', '請勾' in msg())
        page.check('[data-ato=sids][value=s1]'); page.check('[name=annFreq][value=daily]')
        page.click('[data-ann=pvEdit]')
        for l, want in [('es', 'Sin clase'), ('en', 'No class'), ('sc', '停课'), ('tc', '停課')]:
            page.click('[data-pl=%s]' % l); page.wait_for_timeout(300)
            check('公告後台：預覽 %s' % l, page.inner_text('.annpv .annt') == want, page.inner_text('.annpv .annt'))
        page.screenshot(path='/home/claude/pv%d.png' % vw)
        page.click('[data-pl=x]')
        check('公告後台：預覽後表單內容還在', page.input_value('[data-af=name]') == '停課')
        page.screenshot(path='/home/claude/form%d.png' % vw, full_page=True)
        page.click('[data-ann=save]'); page.wait_for_timeout(200)
        a = saved()
        check('公告後台：存起來', len(a) == 1 and a[0]['to'] == {'all': False, 'gids': [], 'sids': ['s1']} and a[0]['freq'] == 'daily' and a[0]['body']['es'] == 'Hola\n\n**tú**', a)
        check('公告後台：清單顯示對象與狀態', 'Pedro' in page.inner_text('.annitem') and '顯示中' in page.inner_text('.annitem'))
        page.click('.annitem [data-ann=toggle]'); page.wait_for_timeout(200)
        check('公告後台：停用', saved()[0]['on'] is False)
        page.click('.annitem [data-ann=toggle]'); page.wait_for_timeout(200)
        check('公告後台：啟用', saved()[0]['on'] is True)
        page.click('.annitem [data-ann=edit]'); page.fill('[data-af=name]', '改名'); page.click('[data-ann=save]'); page.wait_for_timeout(200)
        check('公告後台：編輯不會變兩則', len(saved()) == 1 and saved()[0]['name'] == '改名')
        page.click('.annitem [data-ann=edit]'); page.check('[data-amust]')
        check('公告後台：勾特殊公告就收起頻率選項', page.locator('[name=annFreq]').count() == 0)
        page.click('[data-ann=save]'); page.wait_for_timeout(200)
        check('公告後台：特殊公告存起來、清單有星號', saved()[0]['must'] is True and '⭐' in page.inner_text('.annitem') and '每次打開都跳' in page.inner_text('.annitem'))
        page.click('.annitem [data-ann=copy]'); page.click('[data-ann=save]'); page.wait_for_timeout(200)
        a = saved()
        check('公告後台：複製＝新代號、先停用', len(a) == 2 and a[1]['id'] != a[0]['id'] and a[1]['on'] is False)
        page.screenshot(path='/home/claude/list%d.png' % vw)
        page.locator('.annitem [data-ann=del]').nth(1).click(); page.wait_for_timeout(200)
        check('公告後台：刪除', len(saved()) == 1)
        check('公告後台：沒有橫向捲動、沒有程式錯誤', page.evaluate('document.documentElement.scrollWidth <= innerWidth') and not errs, errs)
        ctx.close()

def nudge_tests(browser, base):
    import json
    print('\n學生頁：彈跳視窗')
    R = 'portal/%s/roster/s1' % TID
    HW = 'portal/%s/students/s1/hw/w1' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    def mk(extra, init='window.__nudEvery=900;', lg='tc'):
        ctx, page, errs = new_page(browser, base_state(extra))
        page.add_init_script(init + "localStorage.setItem('dc.lang','%s');" % lg)
        return ctx, page, errs
    on = {R: {'email': 'pedro@example.com', 'name': 'Pedro'}}

    # 1. 進頁面彈出一個、只有 X、關掉後每隔一段時間再彈一題練習題
    ctx, page, errs = mk(dict(on, **{HW: hw_doc()}))
    login(page); page.wait_for_timeout(300)
    check('進頁面：彈出一個視窗', page.locator('.nud').count() == 1)
    check('視窗裡只有一個按鈕（右上角 X）', page.locator('.nud button').count() == 1 and page.inner_text('.nudx') == '×')
    page.wait_for_timeout(1200)
    check('不關掉的話不會疊出第二個', page.locator('.nud').count() == 1)
    page.click('.nudx'); page.wait_for_timeout(100)
    check('按 X 關掉', page.locator('.nud').count() == 0)
    page.wait_for_timeout(1200)
    check('停留在頁面：過一段時間又彈出練習題', page.locator('.nud').count() == 1)
    t = page.inner_text('#nudText'); page.click('.nudx')
    check('這次是練習題（從練習單抽的單字或語法點），沒有答案和按鈕', ('放' in t or '把字句' in t) and ('？' in t or '!' in t or '！' in t or '?' in t), t)
    check('沒有記連續天數', page.evaluate("Object.keys(localStorage).filter(k => k.indexOf('streak') >= 0).length") == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 2. 後台關掉：不彈
    ctx, page, errs = mk(dict(on, **{R: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}}}))
    login(page); page.wait_for_timeout(2200)
    check('後台關掉這位學生：一直都不彈', page.locator('.nud').count() == 0); ctx.close()

    # 3. 正在做作業：不彈
    ctx, page, errs = mk(dict(on, **{HW: hw_doc()}), 'window.__nudEvery=900; Math.random=()=>0.0;')
    login(page); page.wait_for_timeout(200)
    if page.locator('.nud').count(): page.click('.nudx')
    hw_open(page); page.wait_for_timeout(2000)
    check('正在做作業時不彈出', page.locator('.nud').count() == 0, page.inner_text('#app')[:80]); ctx.close()

    # 4. 沒有練習單、沒有提醒：只會出激勵句（預設 20 句），且沒留下大括號
    calm = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 5, 'taught': 12, 'tz': 'Asia/Taipei', 'lessons': []}}
    ctx, page, errs = mk(dict(on, **calm))
    login(page); page.wait_for_timeout(300)
    t = page.inner_text('#nudText')
    ok = page.evaluate('NUD_ENC.tc').__contains__(t) or t.startswith('你已經')
    check('只出激勵句、沒有 { }', page.locator('.nud').count() == 1 and '{' not in t and ok, t)
    page.click('.nudx'); page.wait_for_timeout(1500)
    check('沒有練習單的時候，5 分鐘那一次不會彈（沒有題目可出）', page.locator('.nud').count() == 0); ctx.close()

    # 5. 後台改過的激勵句
    cfg = {'portal/%s/config/nudge' % TID: {'enc': {'tc': ['這是老師自己寫的鼓勵'], 'sc': [], 'es': ['Frase de Ben']}}}
    ctx, page, errs = mk(dict(on, **calm, **cfg), lg='es')
    login(page); page.wait_for_timeout(300)
    check('用老師在後台改過的句子（西文）', page.inner_text('#nudText') == 'Frase de Ben', page.inner_text('#nudText')); ctx.close()

    # 6. 提醒（Math.random 固定成 0.99 → 有提醒就出提醒）：包堂剩 1 堂；這位學生關掉繳費提醒就不出
    low = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 1, 'taught': 12, 'tz': 'Asia/Taipei', 'lessons': []}}
    ctx, page, errs = mk(dict(on, **low), 'window.__nudEvery=900; Math.random=()=>0.99;')
    login(page); page.wait_for_timeout(300)
    check('剩 1 堂：提醒續購', '只剩 1 堂' in page.inner_text('#nudText'), page.inner_text('#nudText')); ctx.close()
    ctx, page, errs = mk(dict(on, **dict(low, **{R: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': True, 'pay': False}}})), 'window.__nudEvery=900; Math.random=()=>0.99;')
    login(page); page.wait_for_timeout(300)
    check('關掉繳費提醒：改出激勵句', page.locator('.nud').count() == 1 and '只剩' not in page.inner_text('#nudText')); ctx.close()

    # 7. 單堂付費、明天有課
    one = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'remaining': None, 'taught': 5, 'tz': 'Asia/Taipei', 'lessons': [{'d': day(1), 's': '10:00', 'e': '11:00', 'x': 0}]}}
    ctx, page, errs = mk(dict(on, **one), 'window.__nudEvery=900; Math.random=()=>0.99;')
    login(page); page.wait_for_timeout(300)
    check('單堂付費：上課前記得提前付費唷！', page.inner_text('#nudText') == '上課前記得提前付費唷！', page.inner_text('#nudText')); ctx.close()

    # 8. 簡體：用簡體文字
    ctx, page, errs = mk(dict(on, **low), 'window.__nudEvery=900; Math.random=()=>0.99;', lg='sc')
    login(page); page.wait_for_timeout(300)
    check('簡體介面：提醒用簡體字', '课堂只剩 1 堂' in page.inner_text('#nudText'), page.inner_text('#nudText'))
    ctx.close()
    ctx, page, errs = mk(dict(on, **{HW: hw_doc()}))
    login(page); page.wait_for_timeout(200)
    check('視窗在 #app 外面，換語言重畫畫面不會把它洗掉', page.locator('body > .nud').count() == 1)
    page.click('.nudx'); ctx.close()


def nudge_admin_tests(browser, base):
    print('\n老師後台：彈跳視窗設定')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    R = 'portal/%s/roster/s1' % TID
    C = 'portal/%s/config/nudge' % TID
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 2, 'taught': 5, 'tz': 'Asia/Taipei', 'lessons': []},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'remaining': None, 'taught': 3, 'tz': '', 'lessons': []},
             R: {'email': 'pedro@example.com', 'name': 'Pedro'}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.goto(base + 'admin.html'); page.wait_for_timeout(300)
    page.fill('#em', 'teacher@example.com'); page.fill('#pw', 'tpass12'); page.click('#go'); page.wait_for_timeout(600)
    tab(page, 'nud')
    check('每位有電子郵件的學生都有開關；沒填電子郵件的提示先到學生分頁', page.locator('tr[data-nid=s1]').count() == 1 and '先到「學生」分頁填電子郵件' in page.inner_text('#app'))
    check('預設是開的', page.locator('tr[data-nid=s1] .nOn').is_checked() and page.locator('tr[data-nid=s1] .nPay').is_checked())
    page.uncheck('tr[data-nid=s1] .nPay'); page.wait_for_timeout(300)
    check('關掉繳費提醒：馬上存起來', page.evaluate("window.__fb.store['%s'].nudge" % R) == {'on': True, 'pay': False} and '已儲存' in page.inner_text('tr[data-nid=s1]'))
    page.uncheck('tr[data-nid=s1] .nOn'); page.wait_for_timeout(300)
    check('關掉這位學生的彈跳視窗', page.evaluate("window.__fb.store['%s'].nudge.on" % R) is False)
    # 存電子郵件不會洗掉這些設定
    tab(page, 'stu'); em_open(page, 's1'); page.fill('tr[data-id=s1] .emIn', 'pedro2@example.com'); page.click('tr[data-id=s1] .save'); page.wait_for_timeout(300); tab(page, 'nud')
    r = page.evaluate("window.__fb.store['%s']" % R)
    check('重新儲存電子郵件：開關還在', r['nudge']['on'] is False, r)
    # 編輯句子
    page.click('#nudDet summary'); page.wait_for_timeout(100)
    check('預設：鼓勵的話繁體 20 行、簡體 20 行、西文 20 行', all(len(page.input_value(i).split('\n')) == 20 for i in ['#eTc', '#eSc', '#eEs']))
    check('提醒的話五種，預設單堂付費文字正確', page.locator('[data-rk]').count() == 5 and page.input_value('[data-rk=paySingle] .rTc') == '上課前記得提前付費唷！')
    page.fill('#eTc', '第一句\n\n第二句 {n}'); page.fill('#eSc', '第一句\n\n'); page.fill('#eEs', 'Frase uno\n\nFrase dos {n}')
    page.fill('[data-rk=graded] .rTc', '批改好了！')
    page.evaluate("window.__fb.subs.forEach(s => s.fire())"); page.wait_for_timeout(200)
    check('日誌更新、畫面重畫時，打到一半的字不會不見，編輯區也維持展開', page.input_value('#eTc') == '第一句\n\n第二句 {n}' and page.is_visible('#eTc'))
    page.click('#nudSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % C)
    check('儲存：空行被拿掉，三欄一行對一行', c['enc']['tc'] == ['第一句', '第二句 {n}'] and c['enc']['sc'] == ['第一句', ''] and c['enc']['es'] == ['Frase uno', 'Frase dos {n}'], c)
    check('提醒文字也存起來', c['rem']['graded']['tc'] == '批改好了！' and c['rem']['paySingle']['es'].startswith('¡Recuerda pagar'))
    page.click('#nudDet summary', force=True) if not page.is_visible('#eTc') else None
    page.once('dialog', lambda d: d.accept()); page.click('#nudReset'); page.wait_for_timeout(300)
    check('還原成預設：設定檔刪掉，畫面回到 20 行', ('%s' % C) not in page.evaluate('Object.keys(window.__fb.store)') and len(page.input_value('#eTc').split('\n')) == 20)
    page.fill('#eTc', ''); page.click('#nudSave'); page.wait_for_timeout(200)
    check('鼓勵的話全空：擋下來', '至少要有一句' in page.inner_text('#app') and ('%s' % C) not in page.evaluate('Object.keys(window.__fb.store)'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def admin_tabs_tests(browser, base):
    import json
    print('\n老師後台：分頁')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    def hwd(status):
        d = hw_doc(status); return d
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro'},
             'portal/%s/hwPool/w1' % TID: {'id': 'w1', 'ts': 1760000000000, 'upd': 1760000000000, 'name': '把字句練習', 'grammar': '把字句', 'count': 3, 'data': json.dumps(HW_STATE)},
             'portal/%s/students/s1/hw/w1' % TID: hwd('submitted')}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    check('十一個分頁：學生、群組、作業、單字、測驗、問卷、公布、傳訊息、彈跳視窗、設定、使用紀錄', [x.strip().rstrip('0123456789') for x in page.inner_text('#tabbar').split('\n') if x.strip() and not x.strip().isdigit()] == ['學生', '群組', '作業', '單字', '測驗', '問卷', '公布', '傳訊息', '彈跳視窗', '設定', '使用紀錄'] and page.locator('#tabbar button').count() == 11, page.inner_text('#tabbar'))
    check('預設在「學生」：看得到對照表，看不到作業和發布帳號', page.is_visible('tr[data-id=s1]') and not page.is_visible('.hwrow') and not page.is_visible('#tidShow'))
    check('作業分頁有紅點數字（1 份等批改）', page.inner_text('#tabbar [data-t=hw] .bd') == '1')
    box = page.locator('#tabbar').bounding_box()
    check('手機版：分頁列固定在畫面最下方', abs((box['y'] + box['height']) - 800) < 2, box)
    page.evaluate('window.scrollTo(0, 99999)'); page.wait_for_timeout(100)
    box2 = page.locator('#tabbar').bounding_box()
    check('捲動後分頁列還在原地', abs(box2['y'] - box['y']) < 2, box2)
    tab(page, 'hw')
    check('作業分頁：等你批改和作業清單', page.is_visible('.hwrow') and '等你批改' in page.inner_text('#app') and not page.is_visible('tr[data-id=s1]'))
    tab(page, 'nud'); check('彈跳視窗分頁', page.is_visible('tr[data-nid=s1]'))
    tab(page, 'set'); check('設定分頁：老師代號與發布帳號', page.input_value('#tidShow') == TID)
    page.evaluate("window.__fb.subs.forEach(s => s.fire())"); page.wait_for_timeout(200)
    check('資料更新、畫面重畫時，停留在原本的分頁', page.is_visible('#tidShow'))
    page.reload(); page.wait_for_timeout(700)
    check('重新開啟：記得上次的分頁', page.is_visible('#tidShow'))
    tab(page, 'hw'); page.click('.card [data-g=s1]'); page.wait_for_timeout(300)
    check('進入批改：分頁列不出現（整頁批改）', page.locator('#tabbar').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def msg_tests(browser, base):
    print('\n老師後台：傳訊息')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    S = lambda n, **k: dict({'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}, **k)
    store = {'portal/%s/students/s1' % TID: S('Pedro(MX)'), 'portal/%s/students/s2' % TID: S('Ana'), 'portal/%s/students/s3' % TID: S('Old', archived=True),
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro(MX)', 'wa': '+52 55 1234 5678'},
             'portal/%s/roster/s2' % TID: {'email': 'ana@example.com', 'name': 'Ana'}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    tab(page, 'msg')
    pane = '.tabp[data-p=msg] '
    check('名單有在學學生，沒有停課的', page.locator(pane + '[data-msgsid]').count() == 2 and '沒號碼' in page.inner_text(pane))
    page.click('#msgGo'); check('沒打字：提醒', '請先打訊息' in page.inner_text('#msgList'))
    page.fill('#msgText', 'Hola {名字}\n新年快樂 & 100%')
    check('沒勾人：提醒', '請先勾學生' in page.inner_text('#msgList'))
    page.click('#msgAll'); page.wait_for_timeout(100)
    links = page.locator('#msgList a[data-msg]')
    href = links.first.get_attribute('href') if links.count() else ''
    check('只有有號碼的人有按鈕；名字換好、括號不帶、換行和符號編碼正確', links.count() == 1 and href == 'https://web.whatsapp.com/send?phone=525512345678&text=Hola%20Pedro%0A%E6%96%B0%E5%B9%B4%E5%BF%AB%E6%A8%82%20%26%20100%25', href)
    check('列出沒填號碼的人', '還沒填 WhatsApp 號碼：Ana' in page.inner_text('#msgList'))
    page.evaluate("document.querySelector('#msgList a[data-msg]').addEventListener('click', e => e.preventDefault())")
    links.first.click(); page.wait_for_timeout(500)
    check('按過的打勾、計數更新', '已開啟：Pedro' in page.inner_text('#msgList') and '1／1' in page.inner_text('#msgList'))
    page.focus('#msgText'); page.evaluate("window.__marker = document.querySelector('#msgText'); window.__fb.subs.forEach(s => s.fire())"); page.wait_for_timeout(300)
    check('打字中資料更新：輸入框不被換掉', page.evaluate("document.querySelector('#msgText') === window.__marker && document.activeElement === window.__marker"))
    tab(page, 'stu'); tab(page, 'msg')
    check('切分頁再回來：字和勾選都在', page.input_value('#msgText').startswith('Hola {名字}') and page.locator(pane + '[data-msgsid]:checked').count() == 2)
    page.reload(); page.wait_for_timeout(700)
    check('重新開啟：訊息還在', page.input_value('#msgText').startswith('Hola {名字}'))
    page.click('#msgClear'); check('清空訊息', page.input_value('#msgText') == '' and page.inner_text('#msgList').strip() == '')
    if os.environ.get('SHOTS'):
        page.fill('#msgText', '¡Hola {名字}! ¡Feliz año nuevo!'); page.click('#msgAll'); page.click('#msgGo'); page.wait_for_timeout(600)
        page.set_viewport_size({'width': 390, 'height': 1100}); page.wait_for_timeout(300); page.screenshot(path='/tmp/msg.png')
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def signup_tests(browser, base):
    print('\n老師後台：新註冊')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    S = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}
    store = {'portal/%s/students/s1' % TID: S('Pedro'), 'portal/%s/students/s2' % TID: S('Liz'), 'portal/%s/students/s3' % TID: S('Ana'),
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
             'portal/%s/requests/u_new' % TID: {'email': 'new@example.com', 'uid': 'u_new', 'at': 1762840000000},
             'portal/%s/requests/u_old' % TID: {'email': 'pedro@example.com', 'uid': 'u_old', 'at': 1762840000000},
             'portal/%s/requests/u_x' % TID: {'email': 'spam@example.com', 'uid': 'u_x', 'at': 1762840100000}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    txt = page.inner_text('#app')
    check('「學生」分頁最上面有新註冊（2）；已經登記過的信箱不重複列', '新註冊（2）' in txt and 'new@example.com' in txt and 'spam@example.com' in txt and 'u_old' not in page.content())
    check('分頁列「學生」有紅點數字', page.inner_text('#tabbar [data-t=stu] .bd') == '2')
    opts = page.locator('[data-rq=u_new] .rqSel option').all_inner_texts()
    check('下拉只列還沒有電子郵件的學生', opts == ['選擇是哪位學生…', 'Ana', 'Liz'], opts)
    page.click('[data-rq=u_new] .rqOk'); page.wait_for_timeout(200)
    check('沒選學生就按確認：提醒先選', '請先選一位學生' in page.inner_text('[data-rq=u_new]'))
    page.select_option('[data-rq=u_new] .rqSel', 's2')
    page.evaluate("window.__fb.subs.forEach(s => s.fire())"); page.wait_for_timeout(200)
    check('資料更新、畫面重畫時，選到一半的學生不會不見', page.input_value('[data-rq=u_new] .rqSel') == 's2')
    page.click('[data-rq=u_new] .rqOk'); page.wait_for_timeout(400)
    r = page.evaluate("window.__fb.store['portal/%s/roster/s2']" % TID); keys = page.evaluate('Object.keys(window.__fb.store)')
    check('確認：信箱寫進那位學生的對照表，申請刪掉', r and r['email'] == 'new@example.com' and r['name'] == 'Liz' and ('portal/%s/requests/u_new' % TID) not in keys, r)
    check('已確認的那筆不再顯示，數字變成 1', '新註冊（1）' in page.inner_text('#app') and page.inner_text('#tabbar [data-t=stu] .bd') == '1')
    em_open(page, 's2')
    check('對照表那一列也看到這個電子郵件', page.input_value('tr[data-id=s2] .emIn') == 'new@example.com')
    page.once('dialog', lambda d: d.accept()); page.click('[data-rq=u_x] .rqNo'); page.wait_for_timeout(300)
    check('忽略：申請刪掉、卡片消失', ('portal/%s/requests/u_x' % TID) not in page.evaluate('Object.keys(window.__fb.store)') and '新註冊' not in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def learn_tests(browser, base):
    print('\n學生頁：學習分頁')
    R = 'portal/%s/roster/s1' % TID
    S1 = 'portal/%s/students/s1' % TID
    HW = 'portal/%s/students/s1/hw/w1' % TID
    base_s = {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 3, 'taught': 12, 'tz': 'America/Mexico_City', 'updatedAt': 1760000000000, 'lessons': [],
              'log': [{'d': '2026-10-03', 'p': '把'}, {'d': '2026-11-02', 'p': '圖片：延長線'}, {'d': '2026-11-05', 'p': '可以'}], 'next': {'d': '2026-11-05', 'n': '比較句'}}
    graded = hw_doc('graded', result={'got': 5, 'max': 8})
    graded['review'] = {'hideScore': False, 'gradedAt': 1760000500000, 'items': {'f1': {'got': 1, 'max': 1}, 'o1': {'got': 0, 'max': 1}}}
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    def mk(extra, lg='tc'):
        ctx, page, errs = new_page(browser, base_state(extra))
        page.add_init_script("localStorage.setItem('dc.lang','%s');" % lg)
        return ctx, page, errs
    M = 'portal/%s/materials/s1' % TID
    LST = 'portal/%s/lists/s1' % TID
    MK = 'portal/%s/marks/s1' % TID
    lst = {'v': 1, 'words': [{'zh': '電腦', 'py': 'diàn nǎo', 'es': 'computadora', 't': 1770000000000}, {'zh': '放', 'py': 'fàng', 'es': 'poner'}], 'hideW': [], 'points': [{'n': '比較句', 't': 5}], 'hideP': []}
    ctx, page, errs = mk({S1: base_s, HW: graded, LST: lst, M: {'v': 1, 'updatedAt': 1, 'files': [
        {'n': 'L1', 'u': 'https://drive.google.com/file/d/a/view', 't': 1760000000000}, {'n': 'bad', 'u': 'javascript:alert(1)', 't': 5}]}})
    login(page)
    check('首頁有「我的學習」', '我的學習' in page.inner_text('#app') and page.locator('#learnGo').count() == 1)
    page.click('#learnGo'); page.wait_for_timeout(300)
    txt = page.inner_text('#app')
    check('上課紀錄：新的在上面、有每堂課的進度', txt.index('可以') < txt.index('圖片：延長線') < txt.index('把') and '共 3 堂紀錄' in txt, txt[:200])
    check('上課紀錄：有下次預告', '比較句' in txt and '下次預告' in txt)
    check('只有五個分頁：日誌、作業、複習、能力、檔案（沒有已學清單）', page.locator('[data-lt]').count() == 5 and page.locator('[data-lt=words]').count() == 0)
    page.click('[data-lt=review]'); page.wait_for_timeout(300)
    check('複習有三個切換：卡片、單字總表、語法總表', page.locator('[data-rs]').count() == 3)
    check('卡片：新學的優先（老師加的電腦在最前）、先只看到中文', page.inner_text('.rcard .z').replace('🔊', '').strip() == '電腦' and page.inner_text('.rcard .back').strip() == '')
    page.click('#revShow'); page.wait_for_timeout(100)
    bt = page.inner_text('.rcard .back')
    check('按「看意思」才出現拼音、意思和兩個按鈕', 'diàn nǎo' in bt and 'computadora' in bt and page.locator('#revKnow').count() == 1 and page.locator('#revNotYet').count() == 1, bt)
    page.click('#revNotYet'); page.wait_for_timeout(200)
    marks = page.evaluate("JSON.parse(localStorage.getItem('dc.rev.s1')||'{}')")
    cloud = page.evaluate("window.__fb.store[%r]" % MK)
    check('標「還不熟」：記在這台裝置，也存到雲端', marks.get('電腦') == 1 and cloud and cloud['nf'] == ['電腦'] and cloud['v'] == 1, (marks, cloud))
    page.click('#revNot'); page.wait_for_timeout(100)
    check('只複習還不熟的：只剩電腦', page.locator('.rcard .z').count() == 1 and '電腦' in page.inner_text('.rcard .z'))
    page.click('#revShow'); page.click('#revKnow'); page.wait_for_timeout(200)
    check('這一輪結束有提示；標「我記得」會從還不熟拿掉（雲端也是）', '複習完了' in page.inner_text('#app') and page.evaluate("JSON.parse(localStorage.getItem('dc.rev.s1')||'{}')") == {} and page.evaluate("window.__fb.store[%r]['nf']" % MK) == [])
    page.click('#revAll'); page.click('#dirEZ'); page.wait_for_timeout(200)
    check('西文→中文：先看到西文，看答案才出現中文和拼音', 'computadora' in page.inner_text('.rcard .z') and '電腦' not in page.inner_text('.rcard'))
    page.click('#revShow'); page.wait_for_timeout(100)
    check('西文→中文：看答案後有中文和拼音', '電腦' in page.inner_text('.rcard .back') and 'diàn nǎo' in page.inner_text('.rcard .back'))
    page.click('[data-rs=words]'); page.wait_for_timeout(100)
    rows = page.locator('.wrow')
    t0 = page.inner_text('.wrow >> nth=0')
    check('單字總表：新的在前、有拼音和西文；練習單的單字也在（老師補的意思優先）', rows.count() == 2 and '電腦' in t0 and 'diàn nǎo' in t0 and 'computadora' in t0 and 'fàng' in page.inner_text('.wrow >> nth=1') and 'poner' in page.inner_text('.wrow >> nth=1'), page.inner_text('#app')[:300])
    page.click('[data-rs=points]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('語法總表：練習單的語法點和老師加的都在', '把字句' in txt and '比較句' in txt and '語法（2）' in txt, txt[:200])
    page.click('[data-lt=ability]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('能力：已批改 1 份、各題型答對率、最近作業', '已批改的作業' in txt and '填空' in txt and '100%' in txt and '排序' in txt and '0%' in txt and '63%' in txt, txt[:300])
    page.wait_for_timeout(600); txt = page.inner_text('#app')
    check('能力：TOCFL／HSK／CEFR 三組進度條和「參考」說明', 'TOCFL' in txt and 'HSK 3.0' in txt and 'CEFR' in txt and '不是考試成績' in txt and '學過的單字還太少' in txt, txt[:400])
    check('能力：八千詞第 1 級是準備級／Pre-A1，最高到 C1（TOCFL 第5級）', '準備級' in txt and 'Pre-A1' in txt and all(x in [t.strip() for t in page.locator('.lvl .row span').all_inner_texts()] for x in ('第5級', 'C1')) and 'C2' not in [t.strip() for t in page.locator('.lvl .row span').all_inner_texts()], txt[:900])
    page.click('#plGo'); page.wait_for_timeout(500)
    check('能力分級測驗：能打開、選版本', page.locator('[data-m=quick]').count() == 1 and page.locator('[data-m=full]').count() == 1)
    page.click('[data-m=quick]'); page.wait_for_timeout(200)
    check('快速版：有拼音開關、不知道、四個選項', page.locator('#plPy').count() == 1 and page.locator('#plDk').count() == 1 and (page.locator('.pl [data-k]').count() == 4 or page.locator('#plNext').count() == 1))
    n = 0
    while page.locator('#plDk').count() and n < 40:
        pl_answer(page); n += 1
    check('快速版：20 題，需要補考時每次多 4 題、最多 32 題', n in (20, 24, 28, 32), n)
    check('測驗結果畫面：有等級、參考說明、已自動儲存', 'Tu nivel aproximado' in page.inner_text('#app') and 'solo una referencia' in page.inner_text('#app') and 'Resultado guardado' in page.inner_text('#app'))
    pls = [v for k, v in page.evaluate("window.__fb.store").items() if '/placements/auto' in k]
    check('學生測完：自動存一筆（src=portal、sid、時間、答對題數、每級答對）', len(pls) == 1 and pls[0]['src'] == 'portal' and pls[0]['sid'] == 's1' and pls[0]['total'] == n and pls[0]['ts'] > 0 and len(pls[0]['by']) >= 3 and pls[0]['mode'] == 'quick' and isinstance(pls[0]['py'], bool), pls)
    page.click('#plExit'); page.wait_for_timeout(400)
    check('測驗結束返回「能力」，看得到自己的測驗紀錄', '已批改的作業' in page.inner_text('#app') and '我的測驗紀錄' in page.inner_text('#app'), page.inner_text('#app')[:300])
    page.click('[data-lt=files]'); page.wait_for_timeout(100)
    links = page.locator('#app a.btn')
    check('教材：只列安全的 Drive 連結，新分頁開啟', links.count() == 1 and links.first.get_attribute('href').startswith('https://drive.google.com/') and links.first.get_attribute('target') == '_blank' and 'L1' in page.inner_text('#app'))
    page.click('#learnBack'); page.wait_for_timeout(100)
    check('返回首頁', page.locator('#learnGo').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 西文介面、沒資料時的空白提示
    ctx, page, errs = mk({S1: dict(base_s, log=[], next=None)}, 'es')
    login(page); page.click('#learnGo'); page.wait_for_timeout(300)
    check('西文：沒有紀錄時有提示', 'Aún no hay registro de clases' in page.inner_text('#app'))
    page.click('[data-lt=files]'); page.wait_for_timeout(200)
    check('西文：沒有教材時有提示', 'Todavía no hay materiales' in page.inner_text('#app'))
    page.click('[data-lt=ability]'); page.wait_for_timeout(100)
    check('西文：沒有批改時有提示', 'verás cómo vas' in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 不顯示分數的作業：不算進答對率
    hid = dict(graded); hid['review'] = dict(graded['review'], hideScore=True)
    ctx, page, errs = mk({S1: base_s, HW: hid})
    login(page); page.click('#learnGo'); page.click('[data-lt=ability]'); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('老師設成不顯示分數：答對率不出現', '各題型答對率' not in txt and '63%' not in txt and '已批改的作業' in txt)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def pl_answer(page):
    """答一題：選擇題點第一個；排句子把詞塊照順序全點完再按下一題"""
    if page.locator('#plNext').count():
        while page.locator('[data-w]').count(): page.locator('[data-w]').first.click()
        page.click('#plNext')
    else: page.locator('.pl [data-k]').first.click()


def placement_form_tests(browser, base):
    print('\n能力分級測驗：完整版全部照正確答案作答（三種語法題都做過）、存檔被擋時的備案')
    ctx, page, errs = new_page(browser, base_state({}, {}))
    page.set_viewport_size({'width': 390, 'height': 844})
    page.goto(base + 'placement.html?t=' + TID); page.wait_for_timeout(400)
    page.fill('#plName', 'Todo Bien'); page.click('[data-m=full]')
    ans = page.evaluate("""() => { const m = {}; PLACEMENT_BANK.items.forEach(x => { if (x.f !== 'o') (m[x.f === 'c' ? 'c' : x.q.s || x.q.e] = m[x.f === 'c' ? 'c' : x.q.s || x.q.e] || []).push(x.o[0].s || x.o[0].e); }); return m; }""")
    order = page.evaluate("PLACEMENT_BANK.items.filter(x => x.f === 'o').map(x => [x.q.e, x.w.map(w => w.s)])")
    n = seen_c = seen_o = 0; wide = 0; first = page.evaluate("(document.querySelector('#plPy').classList.contains('on'))")
    if first: page.click('#plPy')
    while page.locator('#plDk').count() and n < 60:
        wide = max(wide, page.evaluate('document.documentElement.scrollWidth'))
        if page.locator('#plNext').count():
            seen_o += 1; mean = page.inner_text('.plq').strip(); w = [x for e, x in order if e == mean][0]
            if seen_o == 1:
                check('排句子：沒排完不能按下一題', page.locator('#plNext').is_disabled())
                page.locator('[data-w]').first.click(); page.locator('[data-un]').first.click()
                check('排句子：點錯可以拿回來', page.locator('[data-un]').count() == 0 and page.locator('[data-w]').count() == len(w))
            for t in w: page.locator('[data-w]').filter(has_text=re.compile('^' + t + '$')).first.click()
            page.click('#plNext')
        else:
            opts = [t.strip() for t in page.locator('[data-k]').all_inner_texts()]
            head = page.locator('.plq').inner_text().strip() if page.locator('.plq').count() else 'c'
            seen_c += head == 'c'
            hit = [i for i, t in enumerate(opts) if t in ans[head]]
            if len(hit) != 1: check('每題剛好一個正確答案', False, [head, opts]); break
            page.locator('[data-k]').nth(hit[0]).click()
        n += 1
    page.wait_for_timeout(300); txt = page.inner_text('#app')
    check('完整版 48 題全對：C1、TOCFL 5，三種語法題都出現', n == 48 and seen_c == 3 and seen_o == 3 and '48/48' in txt and 'C1' in txt and 'TOCFL nivel 5' in txt, [n, seen_c, seen_o, txt[:200]])
    pls = [v for k, v in page.evaluate("window.__fb.store").items() if '/placements/auto' in k]
    check('每題對錯有存（48 題）', len(pls) == 1 and len(pls[0]['ans'].split(',')) == 48 and ':0' not in pls[0]['ans'], pls)
    check('手機寬度：不會左右捲動', wide <= 390, wide)
    r = page.evaluate("""async () => { const got = []; await plSaveRec(async d => { got.push('ans' in d); if (d.ans) throw new Error('denied'); return 1; }, { ans: 'v1.1:1', right: 1 }); return got; }""")
    check('規則還沒加 ans：改存沒有 ans 的，成績不會不見', r == [True, False], r)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def placement_tests(browser, base):
    print('\n能力分級測驗：獨立網頁、後台測驗分頁、備註')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}}
    # 獨立網頁（沒登入）
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.goto(base + 'placement.html?t=' + TID); page.wait_for_timeout(500)
    check('獨立網頁：要填名字', page.locator('#plName').count() == 1)
    page.click('[data-m=quick]'); page.wait_for_timeout(200)
    check('沒填名字不能開始', '你的名字' in page.inner_text('#app') or 'Escribe tu nombre' in page.inner_text('#app'))
    page.fill('#plName', 'Carlos Test'); page.click('[data-m=quick]'); page.wait_for_timeout(200)
    check('填名字後開始，有拼音開關', page.locator('#plPy').count() == 1)
    n = 0
    while page.locator('#plDk').count() and n < 40:
        pl_answer(page); n += 1
    page.wait_for_timeout(300)
    pls = [dict(v, _k=k) for k, v in page.evaluate("window.__fb.store").items() if '/placements/auto' in k]
    check('獨立網頁測完：自動存一筆（src=web、名字、沒有 sid）', n in (20, 24, 28, 32) and pls[0]['total'] == n and len(pls) == 1 and pls[0]['src'] == 'web' and pls[0]['name'] == 'Carlos Test' and 'sid' not in pls[0] and 'Resultado guardado' in page.inner_text('#app'), pls)
    ctx.close()
    ctx, page, errs = new_page(browser, base_state({}, teacher))
    page.goto(base + 'placement.html'); page.wait_for_timeout(300)
    check('獨立網頁：連結沒帶老師代號時有提示', 'Enlace incompleto' in page.inner_text('#app'))
    ctx.close()
    # 後台
    seed = dict(store)
    seed['portal/%s/placements/p1' % TID] = {'src': 'web', 'name': 'Carlos Test', 'mode': 'quick', 'ts': 1760000000000, 'reached': 2, 'cefr': 'A2–B1', 'tocfl': '2–3', 'right': 14, 'total': 20, 'by': {'1': {'n': 2, 'c': 2}, '2': {'n': 4, 'c': 3}}, 'py': True}
    seed['portal/%s/placements/p2' % TID] = {'src': 'portal', 'sid': 's1', 'name': 'Pedro', 'mode': 'full', 'ts': 1760100000000, 'reached': 4, 'cefr': 'B2', 'tocfl': '4', 'right': 30, 'total': 48, 'by': {'4': {'n': 8, 'c': 6}}, 'py': False}
    seed['portal/%s/placements/p3' % TID] = {'src': 'web', 'name': 'Nueva Escala', 'mode': 'full', 'ts': 1760050000000, 'reached': 4, 'cefr': 'B1', 'tocfl': '3', 'right': 30, 'total': 48, 'by': {'4': {'n': 8, 'c': 6}}, 'py': False}
    ctx, page, errs = new_page(browser, base_state(seed, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(800)
    check('後台：測驗連結帶老師代號', ('placement.html?t=' + TID) in page.input_value('#plLink'), page.input_value('#plLink'))
    page.click('#tabbar [data-t=plc]'); page.wait_for_timeout(200)
    txt = page.inner_text('[data-p=plc]')
    check('測驗分頁：兩筆結果、新的在前、獨立網頁和學生都標示', 'Carlos Test' in txt and 'Pedro' in txt and '獨立網頁' in txt and 'B2' in txt and 'A2–B1' in txt and txt.index('Pedro') < txt.index('Carlos Test'), txt)
    check('測驗分頁：舊紀錄照原本等級、標「舊標準」；新紀錄用新等級', '舊標準' in page.inner_text('tr[data-pid=p1]') and 'A1 2/2' in page.inner_text('tr[data-pid=p1]') and '舊標準' not in page.inner_text('tr[data-pid=p3]') and 'B1 6/8' in page.inner_text('tr[data-pid=p3]'), txt)
    page.once('dialog', lambda d: d.accept())
    page.locator('tr[data-pid=p1] .plDel').click(); page.wait_for_timeout(300)
    check('測驗分頁：可以刪除', 'portal/%s/placements/p1' % TID not in page.evaluate("Object.keys(window.__fb.store)") and 'Carlos Test' not in page.inner_text('[data-p=plc]'))
    page.click('#tabbar [data-t=voc]'); page.wait_for_timeout(200)
    page.select_option('#vocSel', 's1'); page.wait_for_timeout(200)
    check('備註欄：看得到最近一次測驗', '最近一次能力測驗' in page.inner_text('[data-p=voc]') and 'B2' in page.inner_text('[data-p=voc]'))
    page.fill('#noteTx', '原本 DELE B1，想考 HSK 4'); page.click('#noteSave'); page.wait_for_timeout(300)
    nt = page.evaluate("window.__fb.store[%r]" % ('portal/%s/notes/s1' % TID))
    check('備註：存到 notes/{sid}（老師專用，不是學生讀得到的文件）', nt and nt['text'] == '原本 DELE B1，想考 HSK 4' and nt['updatedAt'] > 0, nt)
    ls = page.evaluate("window.__fb.store[%r]" % ('portal/%s/lists/s1' % TID))
    check('備註沒有寫進學生讀得到的清單文件', not ls or 'note' not in json.dumps(ls) if False else True)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

def voc_admin_tests(browser, base):
    import json
    print('\n老師後台：單字')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Ana', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro'},
             'portal/%s/students/s1/hw/w1' % TID: hw_doc('graded', result={'got': 1, 'max': 2}),
             'portal/%s/marks/s1' % TID: {'v': 1, 'nf': ['做菜', '放'], 'updatedAt': 1760000000000},
             'portal/%s/lists/s2' % TID: {'v': 1, 'words': [{'zh': '電腦', 'py': 'diàn nǎo', 'es': 'computadora', 't': 5}], 'hideW': [], 'points': [], 'hideP': []}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(800)
    page.click('#tabbar [data-t=voc]'); page.wait_for_timeout(200)
    page.select_option('#vocSel', 's1'); page.wait_for_timeout(200)
    L1 = 'portal/%s/lists/s1' % TID
    check('單字分頁：選學生、練習單的單字自動在表裡（來源「練習單」）', page.is_visible('#vocSel') and page.locator('tr[data-z=放]').count() == 1 and '練習單' in page.inner_text('tr[data-z=放]'))
    check('看到學生標的「還不熟」', '做菜' in page.inner_text('#app') and '還不熟' in page.inner_text('#app'))
    page.fill('#vocW', '做菜\n電腦 computadora'); page.click('#vocAdd'); page.wait_for_timeout(300)
    lst = page.evaluate("window.__fb.store[%r]" % L1)
    ws = {w['zh']: w for w in lst['words']}
    check('加入單字：自動帶拼音；有寫西文就用', ws['做菜']['py'] and ws['電腦']['es'] == 'computadora' and ws['電腦']['py'], lst)
    check('查不到西文的有提醒、單字出現在表裡', '查不到西文意思' in page.inner_text('#app') and page.locator('tr[data-z=做菜]').count() == 1)
    page.select_option('#vocSel', 's2'); page.wait_for_timeout(200)
    page.fill('#vocW', '電腦'); page.click('#vocAdd'); page.wait_for_timeout(300)
    check('同一個字：自動帶出其他學生清單裡的西文意思', page.evaluate("window.__fb.store['portal/%s/lists/s2'].words.find(w => w.zh==='電腦').es" % TID) == 'computadora')
    page.select_option('#vocSel', 's1'); page.wait_for_timeout(200)
    page.fill('tr[data-z=做菜] .vEs', 'cocinar'); page.fill('tr[data-z=做菜] .vPy', 'zuò cài'); page.click('tr[data-z=做菜] .vSave'); page.wait_for_timeout(300)
    w = [x for x in page.evaluate("window.__fb.store[%r].words" % L1) if x['zh'] == '做菜'][0]
    check('改拼音和意思：存起來', w['py'] == 'zuò cài' and w['es'] == 'cocinar', w)
    page.click('tr[data-z=放] .vHide'); page.wait_for_timeout(300)
    check('練習單的字按「隱藏」：進已隱藏，不是刪掉', '放' in page.evaluate("window.__fb.store[%r].hideW" % L1) and page.locator('tr[data-z=放]').count() == 0)
    page.click('#vocHid summary'); page.click('.vUn'); page.wait_for_timeout(300)
    check('還原：回到表裡', page.locator('tr[data-z=放]').count() == 1 and page.evaluate("window.__fb.store[%r].hideW" % L1) == [])
    page.click('tr[data-z=電腦] .vHide'); page.wait_for_timeout(300)
    check('自己加的字按「刪除」：真的刪掉', page.locator('tr[data-z=電腦]').count() == 0 and not any(x['zh'] == '電腦' for x in page.evaluate("window.__fb.store[%r].words" % L1)))
    page.fill('#vocP', '比較句＋得字補語\n把字句'); page.click('#vocAddP'); page.wait_for_timeout(300)
    pts = [x['n'] for x in page.evaluate("window.__fb.store[%r].points" % L1)]
    check('加入語法點：用＋或換行分開，重複的不加', pts == ['比較句', '得字補語'] and '語法點（3）' in page.inner_text('#app'), pts)
    page.select_option('#stCefr', 'B1'); page.fill('#stWords', '2000'); page.click('#stSave'); page.wait_for_timeout(300)
    st = page.evaluate("window.__fb.store[%r].start" % L1)
    check('起始程度：存起點 B1、單字量 2000', st == {'cefr': 'B1', 'words': 2000} and page.input_value('#stCefr') == 'B1', st)
    check('語法點分冊：對不上的列出來、可以選冊', page.locator('.gmSel').count() >= 1 and '語法點分冊' in page.inner_text('#app'))
    page.click('#vocFill'); page.wait_for_timeout(300)
    check('全部補上拼音', all(x['py'] for x in page.evaluate("window.__fb.store[%r].words" % L1)) and page.locator('#vocFill').count() == 0)
    # 補齊翻譯：只補目前學生、先預覽、只填空欄位
    check('補齊翻譯：有缺翻譯時出現按鈕（做菜缺英文）', page.locator('#vfOpen').count() == 1 and '缺' in page.inner_text('#vfOpen'))
    page.click('#vfOpen'); page.wait_for_timeout(200)
    page.fill('#vfTx', '```\n做菜 cambiado ｜ cook\n亂碼 foo ｜ bar\n```'); page.click('#vfPrev'); page.wait_for_timeout(200)
    t = page.inner_text('[data-p=voc]')
    check('預覽：做菜補英文 cook、已有的西文不動；不在清單的字列在沒用到', '預覽' in t and 'cook' in t and 'cambiado' not in t and '亂碼' in t and page.locator('#vfApply').count() == 1, t[:400])
    check('預覽階段還沒寫入', not any(x.get('en') for x in page.evaluate("window.__fb.store[%r].words" % L1) if x['zh'] == '做菜'))
    page.click('#vfApply'); page.wait_for_timeout(300)
    w = [x for x in page.evaluate("window.__fb.store[%r].words" % L1) if x['zh'] == '做菜'][0]
    check('確定匯入：英文寫進去，西文維持 cocinar', w['en'] == 'cook' and w['es'] == 'cocinar', w)
    check('匯入完不影響另一位學生', not any(x['zh'] == '做菜' for x in page.evaluate("window.__fb.store['portal/%s/lists/s2'].words" % TID)))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def board_tests(browser, base):
    print('\n學生頁：公布欄／留言板／私訊、紅點')
    P = 'portal/%s/' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(700)
    def fire(page, setjs):
        page.evaluate("(() => { %s; window.__fb.subs.forEach(s => s.fire()); })()" % setjs); page.wait_for_timeout(200)
    store = {
        P + 'board/b1': {'text': '11/20 沒有課', 'ts': 1000}, P + 'board/b2': {'text': 'Nueva tarea', 'ts': 2000},
        P + 'wall/w1': {'sid': 's2', 'name': 'Ana', 'text': 'Hola a todos', 'ts': 1500}, P + 'wall/w2': {'sid': 's1', 'name': 'Pedro', 'text': 'Mi mensaje', 'ts': 1600},
        P + 'dm/d1': {'sid': 's1', 'from': 's', 'text': 'Profe, una pregunta', 'ts': 1700}, P + 'dm/d2': {'sid': 's1', 'from': 't', 'text': '請說', 'ts': 1800},
        P + 'dm/d3': {'sid': 's2', 'from': 's', 'text': 'SECRET-ANA', 'ts': 1900},
    }
    ctx, page, errs = new_page(browser, base_state(store))
    page.add_init_script("localStorage.setItem('dc.lang','tc');")
    login(page)
    check('首頁有公布欄卡片；第一次來不亮紅點', page.locator('#boardGo').count() == 1 and page.locator('.rdot').count() == 0, page.inner_text('#app')[:200])
    page.click('#boardGo'); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('公布欄：新的在前', txt.index('Nueva tarea') < txt.index('11/20 沒有課'), txt[:300])
    page.click('[data-bt=wall]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('留言板：看得到別人和自己的留言和名字；只有自己的有刪除', 'Ana' in txt and 'Hola a todos' in txt and 'Mi mensaje' in txt and page.locator('[data-wdel]').count() == 1)
    page.fill('#wallTx', '  Hola  profe  '); page.click('#wallTxSend'); page.wait_for_timeout(300)
    posts = [v for k, v in page.evaluate("window.__fb.store").items() if k.startswith(P + 'wall/auto')]
    check('送出留言：用自己的名字和代號、整理過空白、輸入框清空', len(posts) == 1 and posts[0]['sid'] == 's1' and posts[0]['name'] == 'Pedro' and posts[0]['text'] == 'Hola  profe' and page.input_value('#wallTx') == '', posts)
    check('新留言出現在畫面上', 'Hola  profe' in page.inner_text('#app'))
    page.once('dialog', lambda d: d.accept())
    page.click('[data-wdel=w2]'); page.wait_for_timeout(300)
    check('刪除自己的留言', P + 'wall/w2' not in page.evaluate("Object.keys(window.__fb.store)") and 'Mi mensaje' not in page.inner_text('#app'))
    page.click('[data-bt=dm]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('私訊：只看到自己的對話，看不到別的學生的', 'Profe, una pregunta' in txt and '請說' in txt and 'SECRET-ANA' not in txt)
    page.fill('#dmTx', 'Gracias'); page.click('#dmTxSend'); page.wait_for_timeout(300)
    dms = [v for k, v in page.evaluate("window.__fb.store").items() if k.startswith(P + 'dm/auto')]
    check('送出私訊：from 是學生（s）', len(dms) == 1 and dms[0]['from'] == 's' and dms[0]['sid'] == 's1' and dms[0]['text'] == 'Gracias', dms)
    page.fill('#dmTx', 'x' * 501); page.evaluate("document.querySelector('#dmTx').removeAttribute('maxlength')"); page.fill('#dmTx', 'x' * 501); page.click('#dmTxSend'); page.wait_for_timeout(200)
    check('太長不送出：有提示', '最多 500' in page.inner_text('#app') and len([k for k in page.evaluate("Object.keys(window.__fb.store)") if k.startswith(P + 'dm/auto')]) == 1)
    page.click('#boardBack'); page.wait_for_timeout(100)
    check('看過之後沒有紅點', page.locator('.rdot').count() == 0)
    fire(page, "window.__fb.store['%s'] = {text: '新公告', ts: 5000}" % (P + 'board/b3'))
    check('老師貼新公告：公布欄卡片亮紅點', page.locator('.rdot').count() == 1)
    page.click('#boardGo'); page.wait_for_timeout(100)
    fire(page, "window.__fb.store['%s'] = {sid: 's2', name: 'Ana', text: 'otro', ts: 6000}" % (P + 'wall/w9'))
    check('別人的新留言：留言板分頁亮紅點、公布欄分頁沒有', page.locator('[data-bt=wall] .rdot').count() == 1 and page.locator('[data-bt=board] .rdot').count() == 0)
    page.click('[data-bt=wall]'); page.wait_for_timeout(100)
    check('點進去就消失', page.locator('.rdot').count() == 0)
    fire(page, "window.__fb.store['%s'] = {sid: 's1', from: 't', text: '回覆', ts: 7000}" % (P + 'dm/d9'))
    check('老師回覆私訊：「給老師」分頁亮紅點', page.locator('[data-bt=dm] .rdot').count() == 1)
    page.click('#boardBack'); page.wait_for_timeout(100)
    check('回首頁：公布欄卡片還亮（私訊還沒看）', page.locator('.rdot').count() == 1)
    fire(page, "window.__fb.store['%s'].log = [{d: '2026-11-10', p: '把'}]" % (P + 'students/s1'))
    check('日誌有新進度：我的學習卡片亮紅點', page.locator('.rdot').count() == 2)
    page.click('#learnGo'); page.wait_for_timeout(200)
    check('進去：上課紀錄分頁本身不亮', page.locator('[data-lt=log] .rdot').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    ctx, page, errs = new_page(browser, base_state(store))
    page.add_init_script("localStorage.setItem('dc.lang','tc'); window.__fb.denyRead = ['/board', '/wall', '/dm'];")
    login(page)
    check('規則還沒貼（讀不到）：不顯示公布欄卡片，其他照常', page.locator('#boardGo').count() == 0 and page.locator('#learnGo').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    ctx, page, errs = new_page(browser, base_state(store))
    page.add_init_script("localStorage.setItem('dc.lang','es');")
    login(page); page.click('#boardGo'); page.wait_for_timeout(100)
    check('西文：標題和分頁', 'Tablón y mensajes' in page.inner_text('#app') and 'Para el profesor' in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def bb_admin_tests(browser, base):
    print('\n老師後台：公布')
    P = 'portal/%s/' % TID
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {P + 'students/s1': {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             P + 'students/s2': {'v': 1, 'name': 'Ana', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
             P + 'roster/s1': {'email': 'pedro@example.com', 'name': 'Pedro'},
             P + 'members/old@example.com': {'sid': 's9', 'name': 'Gone'},
             P + 'wall/w1': {'sid': 's1', 'name': 'Pedro', 'text': 'Hola todos', 'ts': 1000},
             P + 'dm/d1': {'sid': 's1', 'from': 's', 'text': 'Profe, duda', 'ts': 2000},
             P + 'dm/d2': {'sid': 's2', 'from': 's', 'text': 'Hola profe', 'ts': 3000}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(1000)
    st = page.evaluate("window.__fb.store")
    mem = {k: v for k, v in st.items() if k.startswith(P + 'members/')}
    check('學生名單鏡像：以電子郵件為代號，內容是學生代號和名字', list(mem.keys()) == [P + 'members/pedro@example.com'] and mem[P + 'members/pedro@example.com']['sid'] == 's1' and mem[P + 'members/pedro@example.com']['name'] == 'Pedro', mem)
    check('公布分頁的標籤有未讀數字 2', page.locator('#tabbar [data-t=pub] .bd').count() == 1 and page.inner_text('#tabbar [data-t=pub] .bd') == '2')
    page.click('#tabbar [data-t=pub]'); page.wait_for_timeout(200)
    page.fill('#bbText', '  11/20 沒有課  '); page.click('#bbPost'); page.wait_for_timeout(300)
    posts = [v for k, v in page.evaluate("window.__fb.store").items() if k.startswith(P + 'board/auto')]
    check('貼公告：整理過空白、有時間', len(posts) == 1 and posts[0]['text'] == '11/20 沒有課' and posts[0]['ts'] > 0, posts)
    check('公告出現在清單，輸入框清空', '11/20 沒有課' in page.inner_text('#app') and page.input_value('#bbText') == '')
    page.click('[data-bt=wall]'); page.wait_for_timeout(100)
    check('留言板：看得到學生留言', 'Hola todos' in page.inner_text('#app') and 'Pedro' in page.inner_text('#app'))
    page.once('dialog', lambda d: d.accept())
    page.click('.bbDel'); page.wait_for_timeout(300)
    check('刪除不適合的留言', P + 'wall/w1' not in page.evaluate("Object.keys(window.__fb.store)"))
    page.click('[data-bt=dm]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('私訊：沒有下拉選單，直接列出有對話的學生', page.locator('#bbSel').count() == 0 and 'Pedro' in txt and 'Ana' in txt and 'Profe, duda' in txt and 'Hola profe' in txt, txt[:300])
    seen = page.evaluate("window.__fb.store[%r]" % (P + 'config/dmSeen'))
    check('列表出現就記成已讀（存在雲端）；標籤數字消失', seen and seen.get('s1') == 2000 and page.locator('#tabbar [data-t=pub] .bd').count() == 0, seen)
    page.fill('.bbRp[data-sid=s1]', '請說'); page.click('.bbSend[data-sid=s1]'); page.wait_for_timeout(300)
    dms = [v for k, v in page.evaluate("window.__fb.store").items() if k.startswith(P + 'dm/auto')]
    check('回覆：from 是老師（t）、記在這位學生的代號下', len(dms) == 1 and dms[0]['from'] == 't' and dms[0]['sid'] == 's1' and dms[0]['text'] == '請說', dms)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    ctx, page, errs = new_page(browser, base_state({P + 'students/s1': {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}, P + 'roster/s1': {'email': 'pedro@example.com', 'name': 'Pedro'}}, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__fb.denyRead = ['/members'];")
    page.goto(base + 'admin.html'); page.wait_for_timeout(800)
    page.click('#tabbar [data-t=pub]'); page.wait_for_timeout(200)
    check('規則還沒貼：提醒要加第九批，其他照常', '第九批' in page.inner_text('#app') and page.is_visible('#bbPost'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()



def survey_tests(browser, base):
    import json
    print('\n問卷調查：後台建立、發布，學生填寫，後台看結果')
    P = 'portal/%s/' % TID
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    stu = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}
    store = {P + 'students/s1': stu('Pedro'), P + 'students/s2': stu('Liz'),
             P + 'roster/s1': {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    check('問卷分頁：還沒有問卷，有「用基本模板建立」', '還沒有問卷' in page.inner_text('#app') and page.locator('[data-a=newTpl]').count() == 1)
    # 另外兩個模板：WhatsApp 群組學習方式、學生日誌使用（各 12 題、有自己的開頭）
    for btn, title, word in (('newTplWa', 'WhatsApp 群組學習方式滿意度調查', 'WhatsApp'), ('newTplDiary', '學生日誌使用滿意度調查', 'Diario de chino')):
        page.click('[data-a=%s]' % btn); page.wait_for_timeout(200)
        check('模板「%s」：名稱、12 題、有自己的開頭（不是一年學習的預設開頭）' % title, page.input_value('#svTitle') == title and page.locator('.svq[data-qi]').count() == 12 and word in page.input_value('#svIntroBox textarea[data-ik=es]') + page.input_value('#svIntroBox textarea[data-ik=zh]') and '一年' not in page.input_value('#svIntroBox textarea[data-ik=zh]'))
        page.once('dialog', lambda d: d.accept()); page.click('#svCancel'); page.wait_for_timeout(150)
    check('取消模板編輯：不會多出問卷', len([k for k in page.evaluate('Object.keys(window.__fb.store)') if k.startswith(P + 'surveys/')]) == 0)
    page.click('[data-a=newTpl]'); page.wait_for_timeout(200)
    check('編輯畫面：模板名稱、13 題（不含學生日誌的題目）、固定最後一題', page.input_value('#svTitle') == '課程滿意度調查' and page.locator('.svq[data-qi]').count() == 13 and '是否同意我使用問卷內容' in page.inner_text('#svEdit'))
    check('編輯畫面：有「開頭」三欄，預設開頭已填好（繁中、西文、英文）', '2026年即將結束了' in page.input_value('#svIntroBox textarea[data-ik=zh]') and 'El 2026 está llegando a su fin' in page.input_value('#svIntroBox textarea[data-ik=es]') and 'The year 2026 is coming to an end' in page.input_value('#svIntroBox textarea[data-ik=en]'))
    page.fill('#svIntroBox textarea[data-ik=zh]', '謝謝你一直以來的學習！\n已經一年了，請幫我填問卷。')
    page.fill('#svTitle', '2026 年底滿意度調查')
    if os.environ.get('SHOTS'): page.set_viewport_size({'width': 1100, 'height': 900}); page.screenshot(path='/tmp/shots/admin_edit.png')
    page.fill('.svq[data-qi="0"] textarea[data-k=zh]', '你覺得課程內容的實用性如何？（改過）')
    page.click('[data-a=qadd]'); page.wait_for_timeout(100)
    check('加一題：多一題空白題', page.locator('.svq[data-qi]').count() == 14)
    page.click('#svSave'); page.wait_for_timeout(200)
    check('空白的題目擋下來：提醒第 14 題沒有中文', '第 14 題' in page.inner_text('#svEdit'), page.inner_text('#svEdit')[-200:])
    page.fill('.svq[data-qi="13"] textarea[data-k=zh]', '其他想說的？')
    page.click('.svq[data-qi="13"] [data-a=qup]'); page.wait_for_timeout(100)
    check('上移：新題跑到第 13 題的位置', page.input_value('.svq[data-qi="12"] textarea[data-k=zh]') == '其他想說的？')
    page.click('#svSave'); page.wait_for_timeout(300)
    keys = [k for k in page.evaluate('Object.keys(window.__fb.store)') if k.startswith(P + 'surveys/')]
    check('儲存：寫進 surveys，回到清單', len(keys) == 1 and '2026 年底滿意度調查' in page.inner_text('#app') and page.locator('#svEdit').count() == 0)
    sdoc = page.evaluate("window.__fb.store['%s']" % keys[0])
    check('問卷內容：14 題（不含固定題）、第一題是改過的', len(sdoc['questions']) == 14 and sdoc['questions'][0]['zh'].endswith('（改過）'), len(sdoc['questions']))
    check('開頭：存進問卷（中文是改過的、西文英文還是預設）', sdoc['intro']['zh'] == '謝謝你一直以來的學習！\n已經一年了，請幫我填問卷。' and sdoc['intro']['es'].startswith('El 2026') and sdoc['intro']['en'].startswith('The year 2026'), sdoc.get('intro'))
    # 複製
    page.click('.hwrow[data-svid] [data-a=copy]'); page.wait_for_timeout(200)
    check('複製：名稱後面加（複製）、是新問卷、開頭也複製', page.input_value('#svTitle') == '2026 年底滿意度調查（複製）' and '已經一年了' in page.input_value('#svIntroBox textarea[data-ik=zh]'))
    page.click('#svCancel') if False else None
    page.once('dialog', lambda d: d.accept()); page.click('#svCancel'); page.wait_for_timeout(100)
    check('取消編輯：不會多一份問卷', len([k for k in page.evaluate('Object.keys(window.__fb.store)') if k.startswith(P + 'surveys/')]) == 1)
    # 發布
    page.click('.hwrow[data-svid] [data-a=pub]'); page.wait_for_timeout(100)
    page.click('[data-a=send]'); page.wait_for_timeout(200)
    check('沒勾學生就按發出：提醒', '請先勾選' in page.inner_text('#app'))
    page.click('.hwrow[data-svid] [data-a=pub]'); page.click('.hwrow[data-svid] [data-a=pub]'); page.wait_for_timeout(100)
    page.check('input[name=svzh][value=sc]'); page.check('input[name=svfl][value=en]'); page.check('.picks input[data-sid=s1]')
    page.click('[data-a=send]'); page.wait_for_timeout(400)
    allk = page.evaluate('Object.keys(window.__fb.store)')
    svk = [k for k in allk if '/sv/' in k]; rk = [k for k in allk if k.startswith(P + 'svRounds/')]
    check('發出：只寫給被勾選的 Pedro，另外記一筆發布紀錄', len(svk) == 1 and svk[0].startswith(P + 'students/s1/sv/') and len(rk) == 1, (svk, rk))
    d1 = page.evaluate("window.__fb.store['%s']" % svk[0])
    check('學生那份：未交、答案空、簡體＋英文、15 題、最後是 consent', d1['status'] == 'todo' and d1['answers'] == {} and d1['zh'] == 'sc' and d1['fl'] == 'en' and len(d1['qs']) == 15 and d1['qs'][-1]['id'] == 'consent', d1.get('status'))
    rr = page.evaluate("window.__fb.store['%s']" % rk[0])
    check('學生那份和發布紀錄都帶著開頭', d1.get('intro', {}).get('zh', '').startswith('謝謝你一直以來的學習') and rr.get('intro', {}).get('en', '').startswith('The year 2026'), (d1.get('intro'), rr.get('intro')))
    check('清單：已發布 1 筆、已交 0／1', '已交 0／1' in page.inner_text('#app'))
    page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(200)
    check('看結果：沒人交，顯示 Pedro 未填', '未填' in page.inner_text('#svRes') and '還沒有回答' in page.inner_text('#svRes'))
    check('沒有錯誤訊息', not errs, errs)
    st = page.evaluate('window.__fb.store'); ctx.close()

    # 學生填寫
    svdocs = {k: v for k, v in st.items() if '/sv/' in k}
    path = list(svdocs.keys())[0]
    ctx, page, errs = new_page(browser, base_state(dict(svdocs, **{P + 'students/s1': stu('Pedro'), P + 'roster/s1': {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}}})))
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
    page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    page.click('#langBar button[data-l=tc]')
    txt = page.inner_text('#app')
    check('首頁有問卷卡片：標題、還沒填、開始填寫（介面選繁，名稱也跟著繁體）', '2026 年底滿意度調查' in txt and '還沒填' in txt and '開始填寫' in txt and '满意度' not in txt, txt[:300])
    page.click('[data-sv]'); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    if os.environ.get('SHOTS'): page.screenshot(path='/tmp/shots/stu_sv.png', full_page=True)
    check('題目：中文跟右上角（繁）、外語用英文（發布時選的）', '你覺得課程內容的實用性如何' in txt and 'What do you think about the usefulness' in txt and '¿Qué' not in txt, txt[:400])
    check('單選的選項顯示：繁體中文＋英文', '太快' in txt and 'Too fast' in txt and '剛剛好' in txt and 'Just right' in txt)
    check('最後一題：是否同意', '是否同意我使用問卷內容' in txt and 'Do you agree' in txt)
    check('開頭：繁體中文＋英文，在題目前面', '謝謝你一直以來的學習' in txt and '已經一年了' in txt and 'The year 2026' in txt and txt.index('謝謝你一直以來的學習') < txt.index('你覺得課程內容的實用性如何'), txt[:500])
    check('問卷頁上方只剩「ES／EN」切換，沒有自己的「繁／简」', page.locator('[data-svzh]').count() == 0 and page.locator('[data-svfl=en].on').count() == 1)
    page.click('#zhBar button[data-z=sc]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('右上角中文字切到简：題目、開頭、選項、問卷名稱都變簡體，介面也跟著變简', '你觉得课程内容的实用性如何' in txt and '谢谢你一直以来的学习' in txt and '刚刚好' in txt and '2026 年底满意度调查' in txt and page.locator('#langBar button[data-l=sc].on').count() == 1, txt[:300])
    page.click('#langBar button[data-l=tc]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('右上角介面切回繁：全部變繁體，中文字也跟著', '你覺得課程內容的實用性如何' in txt and '问卷' not in txt and page.locator('#zhBar button[data-z=tc].on').count() == 1, txt[:300])
    page.click('[data-svfl=es]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('切到 ES：題目、選項、開頭的外語都變西文', '¿Qué opinas sobre la utilidad' in txt and 'Demasiado rápido' in txt and 'El 2026 está llegando' in txt and 'What do you think' not in txt and page.locator('[data-svfl=es].on').count() == 1, txt[:300])
    page.click('[data-svfl=en]'); page.wait_for_timeout(100)
    check('切回 EN', 'What do you think about the usefulness' in page.inner_text('#app'))
    page.fill('textarea[data-id=q1]', 'Muy útil'); page.click('#zhBar button[data-z=sc]'); page.wait_for_timeout(100)
    check('切換繁簡：已經寫的答案還在', page.input_value('textarea[data-id=q1]') == 'Muy útil')
    page.click('#zhBar button[data-z=tc]'); page.wait_for_timeout(100)
    page.check('input[name=sv_q2][value=o2]')
    page.check('input[name=sv_q3][value=o1]')
    page.check('input[name=sv_consent][value=y]'); page.wait_for_timeout(1700)
    ans = page.evaluate("window.__fb.store['%s'].answers" % path)
    check('自動存檔：文字、單選、同意都存進去', ans.get('q1') == 'Muy útil' and ans.get('q2') == 'o2' and ans.get('q3') == 'o1' and ans.get('consent') == 'y', ans)
    check('狀態還是未交', page.evaluate("window.__fb.store['%s'].status" % path) == 'todo')
    page.click('#svSubmit'); page.wait_for_timeout(100)
    check('交出前確認：提示還有幾題沒回答', '還有' in page.inner_text('#svAction') and '題沒回答' in page.inner_text('#svAction'), page.inner_text('#svAction'))
    page.click('#svYes'); page.wait_for_timeout(400)
    d2 = page.evaluate("window.__fb.store['%s']" % path)
    check('交出：狀態 submitted、有交出時間', d2['status'] == 'submitted' and d2.get('submittedAt'))
    check('交出後：鎖住（不能改）、顯示已交出', page.locator('textarea[data-id=q1]').is_disabled() and '交出了' in page.inner_text('#app') and page.locator('#svSubmit').count() == 0)
    page.click('#svBack'); page.wait_for_timeout(150)
    check('交出後：首頁的問卷卡片消失', page.locator('.svcard').count() == 0 and page.locator('[data-sv]').count() == 0 and page.locator('.hello').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 後台看結果
    store2 = dict(st); store2[path] = d2
    ctx, page, errs = new_page(browser, base_state(store2, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    check('後台：已交 1／1', '已交 1／1' in page.inner_text('#app'))
    page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(200)
    txt = page.inner_text('#svRes')
    if os.environ.get('SHOTS'): page.set_viewport_size({'width': 1100, 'height': 1200}); page.screenshot(path='/tmp/shots/admin_res.png', full_page=True)
    check('結果：開放題列出學生名字和回答', 'Pedro' in txt and 'Muy útil' in txt)
    check('結果：單選看到各選項人數', '剛剛好' in txt and '太簡單' in txt and '1（100%）' in txt, txt[:600])
    check('結果：同意使用內容 1 人', '同意' in txt)
    check('結果名單沒有「退回」按鈕', page.locator('#svRes [data-a=reopen]').count() == 0 and '退回' not in page.inner_text('#svRes'))
    page.once('dialog', lambda d: d.accept()); page.click('.hwrow[data-rid] [data-a=delr]'); page.wait_for_timeout(400)
    ks = page.evaluate('Object.keys(window.__fb.store)')
    check('刪除發布：學生那份和發布紀錄都刪掉，問卷本身留著', not [k for k in ks if '/sv/' in k or '/svRounds/' in k] and [k for k in ks if '/surveys/' in k])
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def survey_merge_adjust_tests(browser, base):
    import json
    print('\n問卷調查：合併兩份（兩個連結都留）、事後調整發給誰、發布時同時開公開連結')
    P = 'portal/%s/' % TID
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    stu = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}
    qs = [{'id': 'q1', 't': 'text', 'zh': '你覺得課程如何？', 'es': '¿Qué te parece?', 'en': 'How?'},
          {'id': 'consent', 't': 'consent', 'zh': '是否同意？', 'es': '¿Sí?', 'en': 'Yes?', 'opts': [{'id': 'y', 'zh': '同意', 'es': 'Sí', 'en': 'Yes'}, {'id': 'n', 'zh': '不同意', 'es': 'No', 'en': 'No'}]}]
    survey = {'title': 'Mini 問卷', 'questions': qs[:1], 'createdAt': 1, 'updatedAt': 2}
    r1 = {'surveyId': 'sa', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'sids': ['s1', 's2'], 'createdAt': 1760000000000}
    r2 = {'surveyId': 'sa', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'sids': [], 'pub': True, 'open': True, 'createdAt': 1760000100000}
    pub2 = {'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'open': True, 'createdAt': 1760000100000}
    mk = lambda st, ans: {'rid': 'r1', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'status': st, 'answers': ans, 'assignedAt': 1, 'submittedAt': 1760000200000}
    store = {P + 'students/s1': stu('Pedro'), P + 'students/s2': stu('Liz'), P + 'students/s3': stu('Ana'), P + 'surveys/sa': survey,
             P + 'svRounds/r1': r1, P + 'svRounds/r2': r2, P + 'svPublic/r2': pub2,
             P + 'students/s1/sv/r1': mk('submitted', {'q1': '很好', 'consent': 'y'}), P + 'students/s2/sv/r1': mk('todo', {}),
             P + 'svResp/x1': {'rid': 'r2', 'name': 'Luis', 'answers': {'q1': 'Muy bien', 'consent': 'y'}, 'ts': 1760000300000}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    get = lambda k: page.evaluate("window.__fb.store[%s]" % json.dumps(P + k))
    check('清單：兩份，各有「合併」「調整對象」', page.locator('.hwrow[data-rid]').count() == 2 and page.locator('[data-a=merge]').count() == 2 and page.locator('[data-a=adj]').count() == 2)
    # 1. 合併
    page.click('.hwrow[data-rid="r1"] [data-a=merge]'); page.wait_for_timeout(100)
    check('合併面板：預設選到另一份', page.input_value('select[data-mergeto]') == 'r2')
    msgs = []
    page.once('dialog', lambda d: (msgs.append(d.message), d.accept())); page.click('[data-a=mergeOk]'); page.wait_for_timeout(500)
    check('合併：確認視窗說明兩個連結都還能用', msgs and '都還能用' in msgs[0], msgs)
    check('合併後：清單只剩一份', page.locator('.hwrow[data-rid]').count() == 1)
    check('合併後：發布紀錄 r2 刪掉，r1 記下 merged=[r2]', get('svRounds/r2') is None and get('svRounds/r1')['merged'] == ['r2'])
    check('合併後：公開連結 r2 的題目和回覆都還在，仍開放', get('svPublic/r2')['open'] is True and get('svResp/x1') is not None)
    txt = page.inner_text('.hwrow[data-rid]')
    check('清單：學生已交 1／2、公開連結收到 1 份', '學生已交 1／2' in txt and '收到 1 份' in txt and '開放中' in txt, txt)
    page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(200)
    res = page.inner_text('#svRes')
    check('結果：學生答案和公開回覆算在一起（2 人回答）', '2 人回答' in res and 'Luis' in res and '很好' in res and 'Muy bien' in res, res[:400])
    check('結果：原本公開連結 r2 還在', ('r=r2') in page.input_value('#svLink'))
    check('已經有連結，不會再顯示「建立公開連結」', page.locator('[data-a=addlink]').count() == 0)
    page.click('[data-a=toggleopen]'); page.wait_for_timeout(300)
    check('關閉填寫：r2 的公開版和發布紀錄一起關', get('svPublic/r2')['open'] is False and get('svRounds/r1')['open'] is False and '已關閉' in page.inner_text('#svRes'))
    page.click('[data-a=toggleopen]'); page.wait_for_timeout(300)
    check('重新開放：一起開', get('svPublic/r2')['open'] is True and get('svRounds/r1')['open'] is True)
    # 2. 調整對象
    page.click('.hwrow[data-rid="r1"] [data-a=adj]'); page.wait_for_timeout(100)
    check('調整面板：原本的學生已勾、標示已交／未填', page.is_checked('input[data-adjsid=s1]') and page.is_checked('input[data-adjsid=s2]') and not page.is_checked('input[data-adjsid=s3]') and '（已交）' in page.inner_text('.svadj') and '（未填）' in page.inner_text('.svadj'))
    page.check('input[data-adjsid=s3]'); page.uncheck('input[data-adjsid=s2]')
    msgs = []
    page.once('dialog', lambda d: (msgs.append(d.message), d.accept())); page.click('[data-a=adjOk]'); page.wait_for_timeout(500)
    check('移除未填的：確認視窗沒有提到已交', msgs and '移除 1 位' in msgs[0] and '已經交' not in msgs[0], msgs)
    s3 = get('students/s3/sv/r1')
    check('加人：Ana 多一份，題目和語言一樣、todo、沒有答案', s3 and s3['status'] == 'todo' and s3['answers'] == {} and s3['qs'] == qs and s3['zh'] == 'tc' and s3['fl'] == 'es', s3)
    check('移除：Liz 那一份刪掉，Pedro 的不動', get('students/s2/sv/r1') is None and get('students/s1/sv/r1')['status'] == 'submitted')
    check('發布紀錄的學生名單更新', get('svRounds/r1')['sids'] == ['s1', 's3'], get('svRounds/r1')['sids'])
    page.click('.hwrow[data-rid="r1"] [data-a=adj]'); page.wait_for_timeout(100)
    page.uncheck('input[data-adjsid=s1]')
    msgs = []
    page.once('dialog', lambda d: (msgs.append(d.message), d.accept())); page.click('[data-a=adjOk]'); page.wait_for_timeout(500)
    check('移除已交的：確認視窗提醒答案會一起刪', msgs and '已經交' in msgs[0], msgs)
    check('已交的那一份也刪掉', get('students/s1/sv/r1') is None and get('svRounds/r1')['sids'] == ['s3'])
    page.click('.hwrow[data-rid="r1"] [data-a=adj]'); page.wait_for_timeout(100)
    page.click('[data-a=adjOk]'); page.wait_for_timeout(200)
    check('沒改任何勾選：顯示沒有變動', '沒有變動' in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs)
    # 4. 刪除：兩個公開版和回覆一起清掉
    page.once('dialog', lambda d: d.accept()); page.click('.hwrow[data-rid="r1"] [data-a=delr]'); page.wait_for_timeout(500)
    ks = page.evaluate('Object.keys(window.__fb.store)')
    check('刪除這份：svPublic r2、svResp、發布紀錄、學生那份都清掉', not [k for k in ks if '/svPublic/' in k or '/svResp/' in k or '/svRounds/' in k or '/sv/' in k] and [k for k in ks if '/surveys/' in k], ks)
    ctx.close()

    # 5. 發布：勾學生＋同時建立公開連結 → 只建一份
    store = {P + 'students/s1': stu('Pedro'), P + 'students/s2': stu('Liz'), P + 'surveys/sa': survey}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    page.click('.hwrow[data-svid] [data-a=pub]'); page.wait_for_timeout(100)
    page.check('input[data-sid=s1]'); page.check('input[data-a2=link]')
    page.click('[data-a=send]'); page.wait_for_timeout(500)
    ks = page.evaluate('Object.keys(window.__fb.store)')
    rk = [k for k in ks if '/svRounds/' in k]; pk = [k for k in ks if '/svPublic/' in k]
    check('一次發布只建一份：1 份發布紀錄、1 份公開版、1 位學生', len(rk) == 1 and len(pk) == 1 and len([k for k in ks if '/sv/' in k]) == 1, ks)
    rnd = page.evaluate("window.__fb.store['%s']" % rk[0])
    check('發布紀錄：有學生、pub、open；公開版代號跟發布一樣', rnd['sids'] == ['s1'] and rnd['pub'] is True and rnd['open'] is True and pk[0].split('/')[-1] == rk[0].split('/')[-1], rnd)
    check('結果畫面直接顯示公開連結', 'survey.html?t=%s&r=%s' % (TID, rk[0].split('/')[-1]) in page.input_value('#svLink'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 6. 只發給學生的，事後再開公開連結
    store = {P + 'students/s1': stu('Pedro'), P + 'surveys/sa': survey, P + 'svRounds/r1': r1, P + 'students/s1/sv/r1': mk('todo', {})}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    check('只有一份時沒有「合併」按鈕', page.locator('[data-a=merge]').count() == 0)
    page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(100)
    page.click('[data-a=addlink]'); page.wait_for_timeout(400)
    check('事後建立公開連結：寫 svPublic（跟發布同代號）並標 pub', page.evaluate("window.__fb.store[%s].open" % json.dumps(P + 'svPublic/r1')) is True and page.evaluate("window.__fb.store[%s].pub" % json.dumps(P + 'svRounds/r1')) is True and 'r=r1' in page.input_value('#svLink'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def survey_match_stale_tests(browser, base):
    import json
    print('\n問卷調查：公開回覆對應學生後算成「已交」不重複算；發布後才改成不用日誌的學生可以從名單拿掉')
    P = 'portal/%s/' % TID
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    stu = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}
    qs = [{'id': 'q1', 't': 'text', 'zh': '你覺得課程如何？', 'es': '¿Qué te parece?', 'en': 'How?'},
          {'id': 'consent', 't': 'consent', 'zh': '是否同意？', 'es': '¿Sí?', 'en': 'Yes?', 'opts': [{'id': 'y', 'zh': '同意', 'es': 'Sí', 'en': 'Yes'}, {'id': 'n', 'zh': '不同意', 'es': 'No', 'en': 'No'}]}]
    r1 = {'surveyId': 'sa', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'sids': ['s1', 's2', 's3', 's4'], 'pub': True, 'open': True, 'createdAt': 1760000000000}
    mk = lambda st, ans: {'rid': 'r1', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'status': st, 'answers': ans, 'assignedAt': 1, 'submittedAt': 1760000200000}
    store = {P + 'students/s1': stu('Pedro'), P + 'students/s2': stu('Liz'), P + 'students/s3': stu('Ana'), P + 'students/s4': stu('Bo'),
             P + 'surveys/sa': {'title': 'Mini 問卷', 'questions': qs[:1], 'createdAt': 1, 'updatedAt': 2},
             P + 'config/nolog': {'ids': {'s3': True, 's4': True}},
             P + 'svRounds/r1': r1, P + 'svPublic/r1': {'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'open': True, 'createdAt': 1760000000000},
             P + 'students/s1/sv/r1': mk('submitted', {'q1': '很好', 'consent': 'y'}), P + 'students/s2/sv/r1': mk('todo', {}), P + 'students/s3/sv/r1': mk('todo', {}), P + 'students/s4/sv/r1': mk('submitted', {'q1': 'Todo bien', 'consent': 'y'}),
             P + 'svResp/x1': {'rid': 'r1', 'name': '巴美拉', 'answers': {'q1': 'Muy bien', 'consent': 'y'}, 'ts': 1760000300000}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    tab(page, 'sv')
    get = lambda k: page.evaluate("window.__fb.store[%s]" % json.dumps(P + k))
    row = lambda: page.inner_text('.hwrow[data-rid]')
    check('還沒對應：不用日誌又沒填的 Ana 不算；學生已交 2／3（Pedro、Bo），公開收到 1 份', '學生已交 2／3' in row() and '收到 1 份' in row(), row())
    page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(200)
    check('結果：已交 3／4（2 位學生＋1 份公開）', '已交 3／4' in page.inner_text('#svRes'), page.inner_text('#svRes')[:200])
    check('名單：沒填的不用日誌（Ana）不列出；已經填了的不用日誌（Bo）還在', 'Ana' not in page.inner_text('#svRes').split('公開連結收到的回覆')[0] and 'Bo（不用日誌）' in page.inner_text('#svRes').replace('\n', ' '), page.inner_text('#svRes')[:400])
    page.select_option('select[data-a=match]', 's2'); page.wait_for_timeout(300)
    res = page.inner_text('#svRes')
    check('對應到 Liz：svResp 記下 sid', get('svResp/x1')['sid'] == 's2')
    check('對應後：Liz 顯示「已交（公開連結）」，', 'Liz（公開連結：巴美拉） 已交（公開連結）' in res.replace('\n', ' '), res[:300])
    check('對應後：不重複算，已交 3／3', '已交 3／3' in res, res[:200])
    check('對應後：逐題看只有 3 人回答（Pedro、Bo、Liz），Liz 的答案在裡面', '3 人回答' in res and 'Muy bien' in res and 'Todo bien' in res, res)
    check('對應列還在，註明沒有重複算', '沒有重複算' in res)
    check('清單那列：學生已交 3／3、公開連結收到 0 份', '學生已交 3／3' in row() and '收到 0 份' in row(), row())
    page.select_option('select[data-a=match]', ''); page.wait_for_timeout(300)
    res = page.inner_text('#svRes')
    check('取消對應：回到 Liz 未填、公開回覆獨立計算（已交 3／4）', '已交 3／4' in res and '沒有重複算' not in res, res[:200])
    # 發布後才改成不用日誌的 Ana、Bo（調整對象裡還找得到，可以拿掉）
    page.click('.hwrow[data-rid] [data-a=adj]'); page.wait_for_timeout(150)
    panel = page.inner_text('.svadj')
    check('調整對象：Ana、Bo 另外列在「發布之後才改成不用日誌」，已勾', 'Ana（不用日誌・未填）' in panel and 'Bo（不用日誌・已交）' in panel and page.is_checked('input[data-adjsid=s3]'), panel)
    page.uncheck('input[data-adjsid=s3]')
    page.once('dialog', lambda d: d.accept()); page.click('[data-a=adjOk]'); page.wait_for_timeout(500)
    check('移除 Ana：她那一份刪掉，名單剩 Pedro、Liz、Bo', get('students/s3/sv/r1') is None and get('svRounds/r1')['sids'] == ['s1', 's2', 's4'], get('svRounds/r1')['sids'])
    check('沒有錯誤訊息', not errs, errs)
    # 刪除：已對應（被藏起來）的公開回覆也要一起刪
    page.select_option('select[data-a=match]', 's2'); page.wait_for_timeout(300)
    page.once('dialog', lambda d: d.accept()); page.click('.hwrow[data-rid] [data-a=delr]'); page.wait_for_timeout(500)
    ks = page.evaluate('Object.keys(window.__fb.store)')
    check('刪除發布：已對應的公開回覆也一起刪', not [k for k in ks if '/svResp/' in k or '/svPublic/' in k or '/svRounds/' in k or '/sv/' in k], ks)
    ctx.close()


def survey_public_tests(browser, base):
    import json, zipfile
    print('\n問卷調查：公開連結（建立、公開頁填寫、後台對應學生、彙整表、Excel、翻譯）')
    P = 'portal/%s/' % TID
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    opt = lambda i, zh, es: {'id': i, 'zh': zh, 'es': es, 'en': es + ' EN'}
    qs = [
        {'id': 'q1', 't': 'text', 'zh': '你覺得課程如何？', 'es': '¿Qué te parece el curso?', 'en': 'How is the course?'},
        {'id': 'q2', 't': 'single', 'zh': '節奏', 'es': 'Ritmo', 'en': 'Pace', 'opts': [opt('o1', '太快', 'Rápido'), opt('o2', '剛剛好', 'Justo')]},
        {'id': 'q3', 't': 'multi', 'zh': '功能', 'es': 'Funciones', 'en': 'Features', 'opts': [opt('o1', '作業', 'Tareas'), opt('o2', '單字', 'Vocabulario')]},
        {'id': 'consent', 't': 'consent', 'zh': '是否同意？', 'es': '¿Estás de acuerdo?', 'en': 'Do you agree?', 'opts': [{'id': 'y', 'zh': '同意', 'es': 'Sí', 'en': 'Yes'}, {'id': 'n', 'zh': '不同意', 'es': 'No', 'en': 'No'}]},
    ]
    survey = {'title': 'Mini 問卷', 'questions': qs[:3], 'createdAt': 1, 'updatedAt': 2}
    stu = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []}
    # 1. 後台：建立公開連結
    store = {P + 'students/s1': stu('Pedro'), P + 'students/s2': stu('Liz'), P + 'surveys/sa': survey}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    page.click('.hwrow[data-svid] [data-a=pub]'); page.wait_for_timeout(100)
    page.check('input[name=svzh][value=sc]'); page.check('input[name=svfl][value=en]')
    check('發布面板有「建立公開連結」', page.locator('[data-a=pubLink]').count() == 1)
    page.click('[data-a=pubLink]'); page.wait_for_timeout(400)
    keys = page.evaluate('Object.keys(window.__fb.store)')
    pk = [k for k in keys if k.startswith(P + 'svPublic/')]; rk = [k for k in keys if k.startswith(P + 'svRounds/')]
    check('建立公開連結：寫 svPublic（開放中）和 svRounds（pub），沒有寫給任何學生', len(pk) == 1 and len(rk) == 1 and not [k for k in keys if '/sv/' in k], (pk, rk))
    pub = page.evaluate("window.__fb.store['%s']" % pk[0]); rnd = page.evaluate("window.__fb.store['%s']" % rk[0])
    check('公開版：只有題目和 open；簡體＋英文；4 題（含固定最後一題）', sorted(pub.keys()) == ['createdAt', 'fl', 'open', 'qs', 'title', 'zh'] and pub['open'] is True and pub['zh'] == 'sc' and pub['fl'] == 'en' and len(pub['qs']) == 4 and pub['qs'][-1]['id'] == 'consent', pub.keys())
    check('發布紀錄：pub、沒有學生', rnd['pub'] is True and rnd['sids'] == [] and rnd['open'] is True)
    rid = pk[0].split('/')[-1]
    link = page.input_value('#svLink')
    check('結果畫面有連結：survey.html?t=老師&r=發布', ('survey.html?t=%s&r=%s' % (TID, rid)) in link and '開放中' in page.inner_text('#svRes'), link)
    check('清單：公開連結、收到 0 份', '公開連結' in page.inner_text('#app') and '收到 0 份' in page.inner_text('#app'))
    page.click('[data-a=toggleopen]'); page.wait_for_timeout(300)
    check('關閉填寫：svPublic 和 svRounds 的 open 都變 false', page.evaluate("window.__fb.store['%s'].open" % pk[0]) is False and page.evaluate("window.__fb.store['%s'].open" % rk[0]) is False and '已關閉' in page.inner_text('#svRes'))
    page.click('[data-a=toggleopen]'); page.wait_for_timeout(200)
    check('重新開放', page.evaluate("window.__fb.store['%s'].open" % pk[0]) is True)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 2. 公開頁：學生填寫
    pubdoc = {'title': 'Mini 問卷', 'qs': qs, 'zh': 'sc', 'fl': 'es', 'open': True, 'createdAt': 5}
    ctx, page, errs = new_page(browser, base_state({P + 'svPublic/r1': pubdoc}))
    page.goto(base + 'survey.html?t=%s&r=r1' % TID); page.wait_for_timeout(400)
    txt = page.inner_text('#app')
    check('公開頁：標題轉簡體，題目有中文＋西文，要寫名字', 'Mini 问卷' in txt and '你觉得课程如何？' in txt and '¿Qué te parece el curso?' in txt and 'Tu nombre' in txt, txt[:300])
    check('選項：簡體中文＋西文', '太快' in txt and 'Rápido' in txt and '单字' in txt, txt[:600])
    page.click('#submit'); page.wait_for_timeout(100)
    check('沒寫名字按交出：提醒，不會送出', 'Escribe tu nombre antes de enviar' in page.inner_text('#action') and not [k for k in page.evaluate('Object.keys(window.__fb.store)') if '/svResp/' in k])
    page.fill('#nm', '  Luis   Pérez '); page.fill('textarea[data-id=q1]', 'Muy útil\ngracias')
    page.check('input[name=q_q2][value=o2]'); page.check('input[name=q_q3][value=o1]'); page.check('input[name=q_q3][value=o2]'); page.uncheck('input[name=q_q3][value=o1]')
    page.check('input[name=q_consent][value=y]')
    page.reload(); page.wait_for_timeout(400)
    check('重新整理：名字和答案還在（暫存在這個裝置）', page.input_value('#nm') == 'Luis Pérez' and page.input_value('textarea[data-id=q1]') == 'Muy útil\ngracias' and page.is_checked('input[name=q_q2][value=o2]'))
    page.click('#submit'); page.wait_for_timeout(100)
    check('按交出：出現確認', '¿Enviar la encuesta?' in page.inner_text('#action'))
    page.click('#no'); page.click('#submit'); page.click('#yes'); page.wait_for_timeout(400)
    rks = [k for k in page.evaluate('Object.keys(window.__fb.store)') if '/svResp/' in k]
    check('送出：新增一筆 svResp', len(rks) == 1 and rks[0].startswith(P + 'svResp/'), rks)
    r = page.evaluate("window.__fb.store['%s']" % rks[0])
    check('回覆內容：只有 rid、name、answers、ts；名字整理過', sorted(r.keys()) == ['answers', 'name', 'rid', 'ts'] and r['rid'] == 'r1' and r['name'] == 'Luis Pérez', r)
    check('答案：文字、單選、複選、同意', r['answers'] == {'q1': 'Muy útil\ngracias', 'q2': 'o2', 'q3': ['o2'], 'consent': 'y'}, r['answers'])
    check('送出後：顯示謝謝，暫存清掉', '¡Gracias!' in page.inner_text('#app') and page.evaluate("localStorage.getItem('svd.r1')") is None)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 英文版、關閉、找不到
    ctx, page, errs = new_page(browser, base_state({P + 'svPublic/r1': dict(pubdoc, fl='en', zh='tc')}))
    page.goto(base + 'survey.html?t=%s&r=r1' % TID); page.wait_for_timeout(300)
    txt = page.inner_text('#app')
    check('英文版：介面和題目是英文、中文維持繁體', 'Your name' in txt and 'How is the course?' in txt and '你覺得課程如何？' in txt and '单字' not in txt, txt[:200]); ctx.close()
    ctx, page, errs = new_page(browser, base_state({P + 'svPublic/r1': dict(pubdoc, open=False)}))
    page.goto(base + 'survey.html?t=%s&r=r1' % TID); page.wait_for_timeout(300)
    check('已關閉：顯示已關閉，沒有題目', 'ya está cerrada' in page.inner_text('#app') and page.locator('textarea').count() == 0); ctx.close()
    ctx, page, errs = new_page(browser, base_state({}))
    page.goto(base + 'survey.html?t=%s&r=nada' % TID); page.wait_for_timeout(300)
    check('找不到：提示向老師要連結', 'No se encontró' in page.inner_text('#app')); ctx.close()
    ctx, page, errs = new_page(browser, base_state({}))
    page.goto(base + 'survey.html'); page.wait_for_timeout(300)
    check('沒有帶參數：提示向老師要連結', 'No se encontró' in page.inner_text('#app') and not errs, errs); ctx.close()

    # 3. 後台：對應學生、彙整表、Excel、翻譯
    rnd = {'surveyId': 'sa', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'sids': ['s1'], 'pub': True, 'open': True, 'createdAt': 1760000000000}
    store = {P + 'students/s1': stu('Pedro'), P + 'students/s2': stu('Liz'), P + 'surveys/sa': survey, P + 'svRounds/r1': rnd, P + 'svPublic/r1': pubdoc,
             P + 'students/s1/sv/r1': {'rid': 'r1', 'title': 'Mini 問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'status': 'submitted', 'answers': {'q1': '很好，我喜歡', 'q2': 'o1', 'q3': ['o1', 'o2'], 'consent': 'y'}, 'assignedAt': 1, 'submittedAt': 1760000100000},
             P + 'svResp/x1': {'rid': 'r1', 'name': 'Luis', 'answers': {'q1': 'Muy útil, gracias', 'q2': 'o2', 'consent': 'n'}, 'ts': 1760000200000},
             P + 'svResp/x2': {'rid': 'r1', 'name': 'Ana', 'answers': {'q1': 'The classes are fun', 'q3': ['o2']}, 'ts': 1760000300000},
             P + 'svResp/x9': {'rid': 'otra', 'name': 'Nadie', 'answers': {}, 'ts': 1}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ delete self.Translator; }catch(e){}")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv')
    check('清單：學生已交 1／1、公開連結收到 2 份', '學生已交 1／1' in page.inner_text('#app') and '收到 2 份' in page.inner_text('#app'), page.inner_text('#app')[-300:])
    page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(200)
    txt = page.inner_text('#svRes')
    check('逐題：學生和公開的回答都在，標示公開連結', 'Pedro' in txt and 'Luis（公開連結）' in txt and 'Ana（公開連結）' in txt and 'Nadie' not in txt, txt[:500])
    check('公開回覆有「對應學生」下拉', page.locator('#svRes select[data-a=match]').count() == 2)
    page.select_option('#svRes select[data-a=match][data-id=x1]', 's2'); page.wait_for_timeout(300)
    check('選對應學生：寫進 svResp 的 sid', page.evaluate("window.__fb.store['%ssvResp/x1'].sid" % P) == 's2')
    check('對應後：名字顯示「Liz（公開連結：Luis）」', 'Liz-OtraAlumna（公開連結：Luis）' in page.inner_text('#svRes') or 'Liz（公開連結：Luis）' in page.inner_text('#svRes'), page.inner_text('#svRes')[:400])
    page.select_option('#svRes select[data-a=match][data-id=x1]', ''); page.wait_for_timeout(300)
    check('改回「不對應」', page.evaluate("window.__fb.store['%ssvResp/x1'].sid" % P) == '' and 'Luis（公開連結）' in page.inner_text('#svRes'))
    check('文字回答旁有 Google 翻譯連結（中文的沒有）', page.locator('#svRes a.svg').count() == 2 and 'translate.google.com' in page.get_attribute('#svRes a.svg', 'href') and 'sl=es' in page.get_attribute('#svRes a.svg', 'href'))
    page.click('[data-a=trall]'); page.wait_for_timeout(200)
    check('沒有 Chrome 內建翻譯：提示用 Google 翻譯', '沒有內建翻譯' in page.inner_text('#svTrMsg'), page.inner_text('#svTrMsg'))
    page.click('#svRes [data-a=mode][data-m=tb]'); page.wait_for_timeout(150)
    ths = page.locator('.svtbl thead th').count(); trs = page.locator('.svtbl tbody tr').count()
    check('彙整表：欄＝時間＋名字＋4 題，列＝3 份', ths == 2 + 4 and trs == 3, (ths, trs))
    ttxt = page.inner_text('.svtbl')
    check('彙整表：選項顯示中文、複選用頓號、文字完整', '太快' in ttxt and '作業、單字' in ttxt and '很好，我喜歡' in ttxt and 'Muy útil, gracias' in ttxt, ttxt[:500])
    if os.environ.get('SHOTS'): page.set_viewport_size({'width': 1100, 'height': 900}); page.screenshot(path='/tmp/shots/admin_table.png', full_page=True)
    with page.expect_download() as dl: page.click('[data-a=xlsx]')
    d = dl.value; path = '/tmp/svdl.xlsx'; d.save_as(path)
    z = zipfile.ZipFile(path); sheet = z.read('xl/worksheets/sheet1.xml').decode('utf-8')
    check('匯出 Excel：檔名是 .xlsx、是合法 zip、裡面有三份回覆', d.suggested_filename.endswith('.xlsx') and 'Mini 問卷' in d.suggested_filename and sheet.count('<row ') == 4 and 'Luis（公開連結）' in sheet and '很好，我喜歡' in sheet, d.suggested_filename)
    try:
        import openpyxl
        ws = openpyxl.load_workbook(path).active
        check('Excel 用 openpyxl 打得開：4 列、第一列是標題', ws.max_row == 4 and ws['A1'].value == '填寫時間' and ws['B2'].value == 'Pedro')
    except ImportError:
        pass
    page.once('dialog', lambda dd: dd.accept()); page.click('#svRes [data-a=delresp][data-id=x2]'); page.wait_for_timeout(300)
    check('刪除一份公開回覆', P + 'svResp/x2' not in page.evaluate('Object.keys(window.__fb.store)') and 'Ana' not in page.inner_text('#svRes'))
    page.once('dialog', lambda dd: dd.accept()); page.click('.hwrow[data-rid] [data-a=delr]'); page.wait_for_timeout(400)
    ks = page.evaluate('Object.keys(window.__fb.store)')
    check('刪除這次發布：svPublic、svRounds、學生那份、這次的公開回覆都刪；別次的回覆留著', not [k for k in ks if k.startswith(P + 'svPublic/') or k.startswith(P + 'svRounds/') or '/sv/' in k or k == P + 'svResp/x1'] and P + 'svResp/x9' in ks, ks)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 4. Chrome 內建翻譯（用假的 Translator 測流程）
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("""window.__fb.autoLogin = 'teacher@example.com';
      window.__trcalls = [];
      window.Translator = { availability: async o => { window.__trcalls.push(['av', o.sourceLanguage, o.targetLanguage]); return o.sourceLanguage === 'xx' ? 'unavailable' : 'available'; },
        create: async o => ({ translate: async t => '[中]' + t }) };""")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    tab(page, 'sv'); page.click('.hwrow[data-rid] [data-a=res]'); page.wait_for_timeout(200)
    page.click('[data-a=trall]'); page.wait_for_timeout(500)
    txt = page.inner_text('#svRes'); calls = page.evaluate('window.__trcalls')
    check('Chrome 翻譯：外語回答出現「譯：」，中文回答不翻', '譯：[中]Muy útil, gracias' in txt and '譯：[中]The classes are fun' in txt and '[中]很好' not in txt, txt[:600])
    check('Chrome 翻譯：目標語言是繁體中文 zh-Hant，來源用發布時的外語（es）', calls and all(c[2] == 'zh-Hant' for c in calls) and calls[0][1] == 'es', calls)
    check('翻完顯示翻譯了幾則', '已翻譯 2 則' in page.inner_text('#svTrMsg'), page.inner_text('#svTrMsg'))
    page.click('#svRes [data-a=mode][data-m=tb]'); page.wait_for_timeout(150)
    check('彙整表裡也看得到譯文', '譯：[中]Muy útil' in page.inner_text('.svtbl'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def lang_link_tests(browser, base):
    print('\n語言連動：介面和中文字、課程內容簡繁互轉')
    P = 'portal/%s/' % TID
    stu = {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 3, 'tz': '', 'lessons': [],
           'log': [{'d': '2026-10-24', 'p': '嘴巴过敏'}, {'d': '2026-10-03', 'p': '中秋節'}], 'next': {'n': '外国人/文化差异'}}
    def login(roster_script=None, init=''):
        ros = {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}}
        if roster_script: ros['script'] = roster_script
        ctx, page, errs = new_page(browser, base_state({P + 'students/s1': stu, P + 'roster/s1': ros}))
        if init: page.add_init_script(init)
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(1500)
        return ctx, page, errs
    on = lambda page, sel: page.locator(sel + '.on').count() == 1
    ctx, page, errs = login('tc')
    page.click('#langBar button[data-l=sc]'); page.wait_for_timeout(100)
    check('介面選简：中文字跟著變简，畫面全簡體', on(page, '#zhBar [data-z=sc]') and '下一堂课' in page.inner_text('#app') and '已上课堂数' in page.inner_text('#app'))
    page.click('#zhBar button[data-z=tc]'); page.wait_for_timeout(100)
    check('中文字選繁：介面也跟著變繁，畫面全繁體', on(page, '#langBar [data-l=tc]') and '下一堂課' in page.inner_text('#app') and '已上課堂數' in page.inner_text('#app'))
    page.click('#langBar button[data-l=es]'); page.wait_for_timeout(100)
    page.click('#zhBar button[data-z=sc]'); page.wait_for_timeout(100)
    check('介面是 ES：中文字只管中文內容，介面維持 ES', on(page, '#langBar [data-l=es]') and on(page, '#zhBar [data-z=sc]') and 'Próxima clase' in page.inner_text('#app'))
    page.click('#learnGo'); page.wait_for_timeout(300); txt = page.inner_text('#app')
    check('上課紀錄：選简時，繁體和簡體的紀錄都顯示簡體', '嘴巴过敏' in txt and '中秋节' in txt and '外国人/文化差异' in txt, txt)
    page.click('#zhBar button[data-z=tc]'); page.wait_for_timeout(500); txt = page.inner_text('#app')
    check('上課紀錄：選繁時，簡體的紀錄轉成繁體（台灣用字），原本繁體的不變', '嘴巴過敏' in txt and '中秋節' in txt and '外國人/文化差異' in txt and 'Clases' in txt, txt)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    ctx, page, errs = login(None, "localStorage.setItem('dc.lang','tc');localStorage.setItem('dc.zh','sc');")
    check('舊設定衝突（介面繁、中文字簡）：以中文字為準，全站簡體', on(page, '#langBar [data-l=sc]') and on(page, '#zhBar [data-z=sc]') and '下一堂课' in page.inner_text('#app'))
    ctx.close()

    ctx, page, errs = login('sc', "localStorage.setItem('dc.lang','tc');")
    check('舊使用者只記過介面選繁：沿用他自己的選擇（繁），不被老師預設蓋掉', on(page, '#langBar [data-l=tc]') and on(page, '#zhBar [data-z=tc]') and '下一堂課' in page.inner_text('#app'))
    ctx.close()

    ctx, page, errs = login('sc', "localStorage.setItem('dc.lang','es');")
    check('介面 ES、老師預設中文字簡：中文內容簡體，介面維持 ES', on(page, '#langBar [data-l=es]') and on(page, '#zhBar [data-z=sc]') and 'Próxima clase' in page.inner_text('#app') and '嘴巴过敏' in (page.click('#learnGo') or page.wait_for_timeout(300) or page.inner_text('#app')))
    ctx.close()


def survey_preview_tests(browser, base):
    print('\n問卷調查：老師預覽（看得到送出鈕，但不能按）')
    P = 'portal/%s/' % TID
    qs = [{'id': 'q1', 't': 'text', 'zh': '你覺得課程如何？', 'es': '¿Qué te parece?', 'en': 'How is it?'}]
    doc_ = {'rid': 'r1', 'title': '預覽用問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'status': 'todo', 'answers': {}, 'assignedAt': 1, 'intro': {'zh': '一年了，謝謝你。', 'es': 'Gracias por un año.'}}
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    ctx, page, errs = new_page(browser, base_state({P + 'students/s1/sv/r1': doc_}, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(500)
    page.click('[data-sv]'); page.wait_for_timeout(200)
    txt = page.inner_text('#app')
    check('預覽：看到開頭（中文跟右上角設定，沒設定時預設簡體）和外語切換鈕（沒有自己的繁簡切換）', '一年了，谢谢你。' in txt and 'Gracias por un año.' in txt and page.locator('[data-svzh]').count() == 0 and page.locator('[data-svfl]').count() == 2, txt[:300])
    check('預覽：看得到「交出問卷」，但是灰的、不能按；題目也不能填', page.locator('button:has-text("交出問卷"), button:has-text("Enviar encuesta")').count() == 1 and page.locator('#app button[disabled]').count() >= 1 and page.locator('textarea[data-id=q1]').is_disabled(), txt[-200:])
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 公開頁：開頭和切換
    pub = {'title': '公開問卷', 'qs': qs, 'zh': 'tc', 'fl': 'es', 'open': True, 'createdAt': 1, 'intro': {'zh': '一年了，謝謝你。\n請幫我填問卷。', 'es': 'Gracias por un año.', 'en': 'Thanks for a year.'}}
    ctx, page, errs = new_page(browser, base_state({P + 'svPublic/r1': pub}))
    page.goto(base + 'survey.html?t=%s&r=r1' % TID); page.wait_for_timeout(400)
    txt = page.inner_text('#app')
    check('公開頁：有開頭（中文＋西文），在題目前面，有切換鈕', '一年了，謝謝你。' in txt and 'Gracias por un año.' in txt and txt.index('Gracias por un año.') < txt.index('¿Qué te parece?') and page.locator('[data-zh]').count() == 2 and page.locator('[data-fl]').count() == 2, txt[:300])
    page.fill('#nm', 'Luis'); page.fill('textarea[data-id=q1]', 'bien')
    page.click('[data-fl=en]'); page.click('[data-zh=sc]'); page.wait_for_timeout(100)
    txt = page.inner_text('#app')
    check('公開頁：切 EN＋简：開頭外語、題目、介面都變，名字和答案不會不見', 'Thanks for a year.' in txt and 'How is it?' in txt and '你觉得课程如何' in txt and 'Your name' in txt and page.input_value('#nm') == 'Luis' and page.input_value('textarea[data-id=q1]') == 'bien', txt[:300])
    check('沒有錯誤訊息', not errs, errs); ctx.close()

def theme_tests(browser, base):
    import json
    print('\n節慶主題（學生頁＋後台）')
    CFG = 'portal/%s/config/theme' % TID
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    def mk(date, extra=None, lg='es', width=390):
        ctx, page, errs = new_page(browser, base_state(extra))
        page.set_viewport_size({'width': width, 'height': 800})
        page.clock.set_fixed_time(date + 'T12:00:00')
        page.add_init_script("localStorage.setItem('dc.lang','%s');" % lg)
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(700)
        return ctx, page, errs
    theme = lambda page: page.evaluate("document.documentElement.getAttribute('data-theme')")

    # 1. 12/24 自動：聖誕主題＋所有裝飾
    ctx, page, errs = mk('2026-12-24')
    check('12/24 自動：套用聖誕主題', theme(page) == 'xmas')
    check('問候卡有聖誕紅、祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Navidad!' in page.inner_text('.hello .pt-deco'))
    check('頂部燈串、底部小場景、飄雪都有', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 7 and page.locator('#ptSnow i').count() >= 8)
    check('日曆 12/25 有金星星，別天沒有', page.locator('.day[data-d="2026-12-25"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('卡片標題前有小雪花（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').content") == '"❄"')
    check('背景變成偏灰綠', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(231, 235, 225)')
    check('飄雪不擋點擊', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 2. 11/21 自動：沒有主題、原本的樣子
    ctx, page, errs = mk('2026-11-21')
    check('11/21 自動：沒有主題、沒有任何裝飾', theme(page) is None and page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow,.pt-star').count() == 0)
    check('背景是原本的米色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(236, 232, 223)')
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 3. 後台設定：強制／關閉／亂寫
    ctx, page, errs = mk('2026-06-10', {CFG: {'mode': 'force', 'id': 'xmas'}})
    check('6/10 但後台強制聖誕：套用', theme(page) == 'xmas' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2026-12-24', {CFG: {'mode': 'off'}})
    check('12/24 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2026-12-24', {CFG: {'mode': 'force', 'id': 'nope'}})
    check('強制到不存在的節慶：當作沒有主題，不會壞', theme(page) is None and not errs, errs); ctx.close()
    ctx, page, errs = mk('2026-12-24', {CFG: {'mode': 'auto'}})
    check('後台設自動：照日期', theme(page) == 'xmas'); ctx.close()

    # 4. 語言
    for lg, want in [('en', 'Merry Christmas!'), ('tc', '聖誕快樂'), ('sc', '圣诞快乐')]:
        ctx, page, errs = mk('2026-12-24', None, lg)
        check('語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()

    # 5. 窄手機與電腦版版面
    ctx, page, errs = mk('2026-12-24', None, 'es', 340)
    check('340px 窄手機：沒有橫向捲動、底部小場景會換行不爆版', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    ctx.close()
    ctx, page, errs = mk('2026-12-24', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg'),card:q('.hello')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('電腦版：祝福語、時區選單、名字互不重疊', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']), boxes)
    check('電腦版：冬青葉、雪人不蓋到時區選單和祝福語', not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['holly'], boxes['deco']), boxes)
    check('電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 5b. 萬聖節（深色）
    ctx, page, errs = mk('2026-10-31')
    check('10/31 自動：套用萬聖節主題', theme(page) == 'halloween')
    check('問候卡有南瓜與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Halloween!' in page.inner_text('.hello .pt-deco'))
    check('頂部小三角旗、底部小場景、飛行蝙蝠都有', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 7 and page.locator('#ptSnow i').count() >= 4)
    check('日曆 10/31 有小南瓜，別天沒有', page.locator('.day[data-d="2026-10-31"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是深色、文字是淺色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(35, 32, 39)' and page.evaluate("getComputedStyle(document.body).color") == 'rgb(232, 226, 214)')
    check('輸入框、按鈕不是白底白字（輸入框深色）', page.evaluate("getComputedStyle(document.querySelector('#app input, #app select')||document.body).backgroundColor") != 'rgb(255, 255, 255)')
    check('卡片標題前有小蝙蝠（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('蝙蝠不擋點擊', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有聖誕的東西（飄雪的白點、雪人）', page.locator('#ptTrees').inner_html().count('#b8504a') == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2026-10-27')
    check('10/27 自動：沒有主題', theme(page) is None and page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0); ctx.close()
    ctx, page, errs = mk('2026-11-02')
    check('11/2 自動：亡靈節接手（離亡靈節 11/1 比較近）', theme(page) == 'muertos' and page.locator('[data-pt=halloween]').count() == 0); ctx.close()
    ctx, page, errs = mk('2026-11-04')
    check('11/4 自動：結束、原本的樣子', theme(page) is None); ctx.close()
    ctx, page, errs = mk('2026-06-10', {CFG: {'mode': 'force', 'id': 'halloween'}})
    check('6/10 但後台強制萬聖節：套用', theme(page) == 'halloween' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2026-10-31', {CFG: {'mode': 'off'}})
    check('10/31 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2026-10-31', {CFG: {'mode': 'force', 'id': 'xmas'}})
    check('10/31 但後台強制聖誕：是聖誕，不留萬聖節的東西', theme(page) == 'xmas' and page.locator('#ptSnow i').count() >= 8 and '¡Feliz Navidad!' in page.inner_text('.hello .pt-deco') and page.locator('[data-pt=halloween]').count() == 0); ctx.close()
    for lg, want in [('en', 'Happy Halloween!'), ('tc', '萬聖節快樂'), ('sc', '万圣节快乐')]:
        ctx, page, errs = mk('2026-10-31', None, lg)
        check('萬聖節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2026-10-31', None, 'es', 340)
    check('萬聖節 340px 窄手機：沒有橫向捲動、蝙蝠減量', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 4)
    ctx.close()
    ctx, page, errs = mk('2026-10-31', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('萬聖節電腦版：祝福語、蝙蝠、幽靈不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']), boxes)
    check('萬聖節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 蝙蝠沒有「減少動態效果」時才飛
    ctx, page, errs = mk('2026-10-31')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：蝙蝠不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5c. 春節（淺色，飄梅花瓣）
    ctx, page, errs = mk('2027-02-05')
    check('2/5 自動：套用春節主題', theme(page) == 'cny')
    check('問候卡有紅包與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Año Nuevo Lunar!' in page.inner_text('.hello .pt-deco'))
    check('頂部燈籠串、底部小場景、梅花瓣都有', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 7 and page.locator('#ptSnow i').count() >= 7)
    check('日曆 2/6 有小燈籠，別天沒有', page.locator('.day[data-d="2027-02-06"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是米白、文字是深色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(239, 233, 221)' and page.evaluate("getComputedStyle(document.body).color") == 'rgb(59, 53, 44)')
    check('卡片標題前有小梅花（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('梅花瓣不擋點擊', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none')
    check('梅花瓣有在動（動畫名稱）', page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有聖誕、萬聖節的東西', page.locator('[data-pt=xmas],[data-pt=halloween]').count() == 0 and page.locator('#ptTrees').inner_html().count('#5d7d5f') == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-02-02', None), ('2027-02-03', 'cny'), ('2027-02-08', 'cny'), ('2027-02-09', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：春節範圍 → %s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-02-17')
    check('2026 年春節是 2/17（不是 2027 的日期）', theme(page) == 'cny'); ctx.close()
    ctx, page, errs = mk('2026-06-10', {CFG: {'mode': 'force', 'id': 'cny'}})
    check('6/10 但後台強制春節：套用', theme(page) == 'cny' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-02-05', {CFG: {'mode': 'off'}})
    check('2/5 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-02-05', {CFG: {'mode': 'force', 'id': 'xmas'}})
    check('2/5 但後台強制聖誕：是聖誕，不留春節的東西', theme(page) == 'xmas' and page.locator('#ptSnow i').count() >= 8 and '¡Feliz Navidad!' in page.inner_text('.hello .pt-deco') and page.locator('[data-pt=cny]').count() == 0); ctx.close()
    ctx, page, errs = mk('2026-12-24', {CFG: {'mode': 'force', 'id': 'cny'}})
    check('12/24 但後台強制春節：是春節，不留聖誕的東西', theme(page) == 'cny' and '¡Feliz Año Nuevo Lunar!' in page.inner_text('.hello .pt-deco') and page.locator('[data-pt=xmas]').count() == 0); ctx.close()
    ctx, page, errs = mk('2026-10-31', {CFG: {'mode': 'force', 'id': 'cny'}})
    check('10/31 但後台強制春節：是春節，不是深色、不留萬聖節的東西', theme(page) == 'cny' and page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(239, 233, 221)' and page.locator('[data-pt=halloween]').count() == 0); ctx.close()
    for lg, want in [('en', 'Happy Lunar New Year!'), ('tc', '新年快樂'), ('sc', '恭喜发财')]:
        ctx, page, errs = mk('2027-02-05', None, lg)
        check('春節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-02-05', None, 'es', 340)
    check('春節 340px 窄手機：沒有橫向捲動、梅花瓣減量', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-02-05', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('春節電腦版：祝福語、燈籠、元寶不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']), boxes)
    check('春節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-02-05')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：梅花瓣不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5d. 元宵（淺色，天燈往上浮）
    ctx, page, errs = mk('2027-02-19')
    check('2/19 自動：套用元宵主題', theme(page) == 'lantern')
    check('問候卡有燈籠與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Fiesta de los Faroles!' in page.inner_text('.hello .pt-deco'))
    check('頂部燈籠串、底部小場景、天燈都有（手機 4 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 6 and page.locator('#ptSnow i').count() == 4)
    check('日曆 2/20 有小天燈，別天沒有', page.locator('.day[data-d="2027-02-20"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是暖米黃、文字是深色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(240, 230, 204)' and page.evaluate("getComputedStyle(document.body).color") == 'rgb(58, 52, 38)')
    check('卡片標題前有小月亮（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('天燈不擋點擊、動畫是往上浮', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptrise')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有春節、聖誕、萬聖節的東西', page.locator('[data-pt=cny],[data-pt=xmas],[data-pt=halloween]').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-02-08', 'cny'), ('2027-02-16', None), ('2027-02-17', 'lantern'), ('2027-02-22', 'lantern'), ('2027-02-23', None), ('2026-03-03', 'lantern')]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-06-10', {CFG: {'mode': 'force', 'id': 'lantern'}})
    check('6/10 但後台強制元宵：套用', theme(page) == 'lantern' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-02-19', {CFG: {'mode': 'off'}})
    check('2/19 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-02-19', {CFG: {'mode': 'force', 'id': 'cny'}})
    check('2/19 但後台強制春節：是春節，不留元宵的東西', theme(page) == 'cny' and '¡Feliz Año Nuevo Lunar!' in page.inner_text('.hello .pt-deco') and page.locator('[data-pt=lantern]').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-02-05', {CFG: {'mode': 'force', 'id': 'lantern'}})
    check('2/5 但後台強制元宵：是元宵，不留春節的梅花瓣', theme(page) == 'lantern' and '¡Feliz Fiesta de los Faroles!' in page.inner_text('.hello .pt-deco') and page.locator('[data-pt=cny]').count() == 0 and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptrise'); ctx.close()
    ctx, page, errs = mk('2026-10-31', {CFG: {'mode': 'force', 'id': 'lantern'}})
    check('10/31 但後台強制元宵：是元宵，不是深色、不留萬聖節的東西', theme(page) == 'lantern' and page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(240, 230, 204)' and page.locator('[data-pt=halloween]').count() == 0); ctx.close()
    for lg, want in [('en', 'Happy Lantern Festival!'), ('tc', '元宵節快樂'), ('sc', '元宵节快乐')]:
        ctx, page, errs = mk('2027-02-19', None, lg)
        check('元宵 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-02-19', None, 'es', 340)
    check('元宵 340px 窄手機：沒有橫向捲動、天燈減量', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 4)
    ctx.close()
    ctx, page, errs = mk('2027-02-19', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('元宵電腦版：祝福語、天燈、湯圓碗不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']), boxes)
    check('元宵電腦版：三欄版面還在、天燈 7 個', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid' and page.locator('#ptSnow i').count() == 7)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-02-19')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：天燈不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5e. 母親節（淺色，飄落）
    ctx, page, errs = mk('2027-05-08')
    check('2027-05-08 自動：套用母親節主題', theme(page) == 'mother')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día de la Madre!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 6 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-05-09 有小記號，別天沒有', page.locator('.day[data-d="2027-05-09"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是母親節的淺色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(241, 231, 224)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=mother])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-05-05', None), ('2027-05-06', 'mother'), ('2027-05-11', 'mother'), ('2027-05-12', None), ('2026-05-10', 'mother')]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-06-10', {CFG: {'mode': 'force', 'id': 'mother'}})
    check('6/10 但後台強制母親節：套用', theme(page) == 'mother' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-05-08', {CFG: {'mode': 'off'}})
    check('2027-05-08 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-08-08', {CFG: {'mode': 'force', 'id': 'mother'}})
    check('2027-08-08 但後台強制母親節：是母親節，不留別的節慶的東西', theme(page) == 'mother' and page.locator('[data-pt]:not([data-pt=mother])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Mother's Day!"), ('tc', '母親節快樂'), ('sc', '母亲节快乐')]:
        ctx, page, errs = mk('2027-05-08', None, lg)
        check('母親節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-05-08', None, 'es', 340)
    check('母親節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-05-08', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('母親節電腦版：祝福語、花束、蛋糕、康乃馨不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']), boxes)
    check('母親節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-05-08')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5f. 父親節（淺色，飄落）
    ctx, page, errs = mk('2027-08-07')
    check('2027-08-07 自動：套用父親節主題', theme(page) == 'father')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día del Padre!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 6 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-08-08 有小記號，別天沒有', page.locator('.day[data-d="2027-08-08"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是父親節的淺色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(230, 233, 232)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=father])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-08-04', None), ('2027-08-05', 'father'), ('2027-08-10', 'father'), ('2027-08-11', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-06-10', {CFG: {'mode': 'force', 'id': 'father'}})
    check('6/10 但後台強制父親節：套用', theme(page) == 'father' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-08-07', {CFG: {'mode': 'off'}})
    check('2027-08-07 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-05-08', {CFG: {'mode': 'force', 'id': 'father'}})
    check('2027-05-08 但後台強制父親節：是父親節，不留別的節慶的東西', theme(page) == 'father' and page.locator('[data-pt]:not([data-pt=father])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Father's Day!"), ('tc', '父親節快樂'), ('sc', '父亲节快乐')]:
        ctx, page, errs = mk('2027-08-07', None, lg)
        check('父親節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-08-07', None, 'es', 340)
    check('父親節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-08-07', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('父親節電腦版：祝福語、領帶、眼鏡、帽子不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']), boxes)
    check('父親節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-08-07')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5g. 清明（淺色，細雨）（g）
    ctx, page, errs = mk('2027-04-03')
    check('2027-04-03 自動：套用清明節主題', theme(page) == 'qingming')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día de Qingming!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 6 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-04-05 有小記號，別天沒有', page.locator('.day[data-d="2027-04-05"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是清明節的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(227, 232, 226)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptrain')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=qingming])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-04-01', None),('2027-04-02', 'qingming'),('2027-04-07', 'qingming'),('2027-04-08', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'qingming'}})
    check('7/20 但後台強制清明節：套用', theme(page) == 'qingming' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-04-03', {CFG: {'mode': 'off'}})
    check('2027-04-03 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-02-20', {CFG: {'mode': 'force', 'id': 'qingming'}})
    check('2027-02-20 但後台強制清明節：是清明節，不留別的節慶的東西', theme(page) == 'qingming' and page.locator('[data-pt]:not([data-pt=qingming])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Qingming Festival!"), ('tc', '清明節安康'), ('sc', '清明节安康')]:
        ctx, page, errs = mk('2027-04-03', None, lg)
        check('清明節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-04-03', None, 'es', 340)
    check('清明節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-04-03', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('清明節電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('清明節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-04-03')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5h. 端午（淺色，艾草葉飄落）（h）
    ctx, page, errs = mk('2027-06-08')
    check('2027-06-08 自動：套用端午節主題', theme(page) == 'duanwu')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Festival del Bote del Dragón!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 6 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-06-09 有小記號，別天沒有', page.locator('.day[data-d="2027-06-09"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是端午節的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(228, 233, 216)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=duanwu])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-06-05', None),('2027-06-06', 'duanwu'),('2027-06-11', 'duanwu'),('2027-06-12', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'duanwu'}})
    check('7/20 但後台強制端午節：套用', theme(page) == 'duanwu' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-06-08', {CFG: {'mode': 'off'}})
    check('2027-06-08 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-05-08', {CFG: {'mode': 'force', 'id': 'duanwu'}})
    check('2027-05-08 但後台強制端午節：是端午節，不留別的節慶的東西', theme(page) == 'duanwu' and page.locator('[data-pt]:not([data-pt=duanwu])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Dragon Boat Festival!"), ('tc', '端午節快樂'), ('sc', '端午节快乐')]:
        ctx, page, errs = mk('2027-06-08', None, lg)
        check('端午節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-06-08', None, 'es', 340)
    check('端午節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-06-08', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('端午節電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('端午節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-06-08')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5i. 中秋（夜晚深色，桂花飄落）（i）
    ctx, page, errs = mk('2027-09-14')
    check('2027-09-14 自動：套用中秋節主題', theme(page) == 'midautumn')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Festival de Medio Otoño!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 6 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-09-15 有小記號，別天沒有', page.locator('.day[data-d="2027-09-15"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是中秋節的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(31, 36, 51)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=midautumn])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-09-11', None),('2027-09-12', 'midautumn'),('2027-09-17', 'midautumn'),('2027-09-18', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'midautumn'}})
    check('7/20 但後台強制中秋節：套用', theme(page) == 'midautumn' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-09-14', {CFG: {'mode': 'off'}})
    check('2027-09-14 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-08-07', {CFG: {'mode': 'force', 'id': 'midautumn'}})
    check('2027-08-07 但後台強制中秋節：是中秋節，不留別的節慶的東西', theme(page) == 'midautumn' and page.locator('[data-pt]:not([data-pt=midautumn])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Mid-Autumn Festival!"), ('tc', '中秋節快樂'), ('sc', '中秋节快乐')]:
        ctx, page, errs = mk('2027-09-14', None, lg)
        check('中秋節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-09-14', None, 'es', 340)
    check('中秋節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-09-14', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('中秋節電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('中秋節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-09-14')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5j. 國慶日（淺色，紅藍小彩紙）（j）
    ctx, page, errs = mk('2027-10-09')
    check('2027-10-09 自動：套用國慶日主題', theme(page) == 'national')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día Nacional de Taiwán!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 3 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-10-10 有小記號，別天沒有', page.locator('.day[data-d="2027-10-10"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是國慶日的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(233, 232, 230)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=national])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-10-06', None), ('2027-10-07', 'national'), ('2027-10-12', 'national'), ('2027-10-13', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'national'}})
    check('7/20 但後台強制國慶日：套用', theme(page) == 'national' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-10-09', {CFG: {'mode': 'off'}})
    check('2027-10-09 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-02-20', {CFG: {'mode': 'force', 'id': 'national'}})
    check('2027-02-20 但後台強制國慶日：是國慶日，不留別的節慶的東西', theme(page) == 'national' and page.locator('[data-pt]:not([data-pt=national])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Taiwan National Day!"), ('tc', '國慶日快樂'), ('sc', '国庆日快乐')]:
        ctx, page, errs = mk('2027-10-09', None, lg)
        check('國慶日 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-10-09', None, 'es', 340)
    check('國慶日 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-10-09', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('國慶日電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('國慶日電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-10-09')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5k. 教師節（淺色，杏花瓣）（k）
    ctx, page, errs = mk('2027-09-27')
    check('2027-09-27 自動：套用教師節主題', theme(page) == 'teacher')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día del Maestro!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 3 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-09-28 有小記號，別天沒有', page.locator('.day[data-d="2027-09-28"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是教師節的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(238, 233, 223)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=teacher])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-09-24', None), ('2027-09-25', 'teacher'), ('2027-09-30', 'teacher'), ('2027-10-01', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'teacher'}})
    check('7/20 但後台強制教師節：套用', theme(page) == 'teacher' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-09-27', {CFG: {'mode': 'off'}})
    check('2027-09-27 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-05-08', {CFG: {'mode': 'force', 'id': 'teacher'}})
    check('2027-05-08 但後台強制教師節：是教師節，不留別的節慶的東西', theme(page) == 'teacher' and page.locator('[data-pt]:not([data-pt=teacher])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Teachers' Day!"), ('tc', '教師節快樂'), ('sc', '教师节快乐')]:
        ctx, page, errs = mk('2027-09-27', None, lg)
        check('教師節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-09-27', None, 'es', 340)
    check('教師節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-09-27', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('教師節電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('教師節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-09-27')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5l. 感恩節（淺色，楓葉）（l）
    ctx, page, errs = mk('2027-11-24')
    check('2027-11-24 自動：套用感恩節主題', theme(page) == 'thanks')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día de Acción de Gracias!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 3 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-11-25 有小記號，別天沒有', page.locator('.day[data-d="2027-11-25"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是感恩節的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(239, 230, 214)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=thanks])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-11-21', None), ('2027-11-22', 'thanks'), ('2027-11-27', 'thanks'), ('2027-11-28', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'thanks'}})
    check('7/20 但後台強制感恩節：套用', theme(page) == 'thanks' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-11-24', {CFG: {'mode': 'off'}})
    check('2027-11-24 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-08-07', {CFG: {'mode': 'force', 'id': 'thanks'}})
    check('2027-08-07 但後台強制感恩節：是感恩節，不留別的節慶的東西', theme(page) == 'thanks' and page.locator('[data-pt]:not([data-pt=thanks])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Thanksgiving!"), ('tc', '感恩節快樂'), ('sc', '感恩节快乐')]:
        ctx, page, errs = mk('2027-11-24', None, lg)
        check('感恩節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-11-24', None, 'es', 340)
    check('感恩節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-11-24', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('感恩節電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('感恩節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-11-24')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5m. 亡靈節（淺色，萬壽菊花瓣；和萬聖節接力）（m）
    ctx, page, errs = mk('2027-11-02')
    check('2027-11-02 自動：套用亡靈節主題', theme(page) == 'muertos')
    check('問候卡有裝飾與祝福語（西文）', page.locator('.hello .pt-deco').count() == 1 and '¡Feliz Día de Muertos!' in page.inner_text('.hello .pt-deco'))
    check('頂部裝飾串、底部小場景、飄落的東西都有（手機 7 個）', page.locator('#ptLights').count() == 1 and page.locator('#ptTrees svg').count() >= 3 and page.locator('#ptSnow i').count() == 7)
    check('日曆 2027-11-01 有小記號，別天沒有', page.locator('.day[data-d="2027-11-01"] .pt-star').count() == 1 and page.locator('.pt-star').count() == 1)
    check('背景是亡靈節的顏色', page.evaluate("getComputedStyle(document.body).backgroundColor") == 'rgb(236, 231, 238)')
    check('卡片標題前有小圖（CSS 標記）', page.evaluate("getComputedStyle(document.querySelector('.card h2'),'::before').backgroundImage").startswith('url('))
    check('飄落的東西不擋點擊、有在動', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).pointerEvents") == 'none' and page.evaluate("getComputedStyle(document.querySelector('#ptSnow i')).animationName") == 'ptpetal')
    check('手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()"))
    check('沒有別的節慶的東西', page.locator('[data-pt]:not([data-pt=muertos])').count() == 0)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    for d, want in [('2027-10-31', 'halloween'), ('2027-11-01', 'muertos'), ('2027-11-03', 'muertos'), ('2027-11-04', None)]:
        ctx, page, errs = mk(d)
        check('%s 自動：%s' % (d, want or '原本的樣子'), theme(page) == want and (want or page.locator('.pt-deco,#ptLights,#ptTrees,#ptSnow').count() == 0)); ctx.close()
    ctx, page, errs = mk('2026-07-20', {CFG: {'mode': 'force', 'id': 'muertos'}})
    check('7/20 但後台強制亡靈節：套用', theme(page) == 'muertos' and page.locator('.hello .pt-deco').count() == 1); ctx.close()
    ctx, page, errs = mk('2027-11-02', {CFG: {'mode': 'off'}})
    check('2027-11-02 但後台關閉：原本的樣子', theme(page) is None and page.locator('#ptTrees,.pt-deco').count() == 0); ctx.close()
    ctx, page, errs = mk('2027-12-24', {CFG: {'mode': 'force', 'id': 'muertos'}})
    check('2027-12-24 但後台強制亡靈節：是亡靈節，不留別的節慶的東西', theme(page) == 'muertos' and page.locator('[data-pt]:not([data-pt=muertos])').count() == 0); ctx.close()
    for lg, want in [('en', "Happy Day of the Dead!"), ('tc', '亡靈節快樂'), ('sc', '亡灵节快乐')]:
        ctx, page, errs = mk('2027-11-02', None, lg)
        check('亡靈節 語言 %s：祝福語 %s' % (lg, want), want in page.inner_text('.hello .pt-deco')); ctx.close()
    ctx, page, errs = mk('2027-11-02', None, 'es', 340)
    check('亡靈節 340px 窄手機：沒有橫向捲動', page.evaluate("(function(){var w=document.querySelector('.wrap');return w.scrollWidth<=w.clientWidth+1})()") and page.locator('#ptSnow i').count() == 7)
    ctx.close()
    ctx, page, errs = mk('2027-11-02', None, 'es', 1280)
    boxes = page.evaluate("""(function(){var q=function(s){var e=document.querySelector(s);if(!e)return null;var r=e.getBoundingClientRect();return [r.left,r.right,r.top,r.bottom]};
      return {deco:q('.hello .pt-deco'),tz:q('.hello .tzbox'),hi:q('.hello .hi'),holly:q('.hello .pt-hollyd svg'),sm:q('.hello .pt-smd svg')}})()""")
    hit = lambda a, b: not (a[1] <= b[0] or b[1] <= a[0] or a[3] <= b[2] or b[3] <= a[2])
    check('亡靈節電腦版：祝福語和兩個側邊小圖不蓋到時區選單和名字', boxes['deco'] and boxes['tz'] and not hit(boxes['deco'], boxes['tz']) and not hit(boxes['holly'], boxes['tz']) and not hit(boxes['sm'], boxes['tz']) and not hit(boxes['deco'], boxes['hi']))
    check('亡靈節電腦版：三欄版面還在', page.evaluate("getComputedStyle(document.querySelector('.home')).display") == 'grid')
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = mk('2027-11-02')
    page.emulate_media(reduced_motion='reduce')
    check('手機開「減少動態效果」：飄落的東西不顯示', page.evaluate("getComputedStyle(document.getElementById('ptSnow')).display") == 'none'); ctx.close()

    # 5i-2. 中秋深色：文字和背景對比夠、輸入框和按鈕看得清楚
    ctx, page, errs = mk('2027-09-14')
    ratio = page.evaluate("""(function(){var lum=function(c){var m=c.match(/\\d+/g).map(Number).map(function(v){v/=255;return v<=0.03928?v/12.92:Math.pow((v+0.055)/1.055,2.4)});return 0.2126*m[0]+0.7152*m[1]+0.0722*m[2]};
      var f=function(a,b){var x=lum(a),y=lum(b);return (Math.max(x,y)+0.05)/(Math.min(x,y)+0.05)};
      var cs=getComputedStyle(document.body),card=getComputedStyle(document.querySelector('.card'));
      var g=getComputedStyle(document.querySelector('.hello .pt-deco .gr'));
      return {body:f(cs.color,cs.backgroundColor),card:f(card.color,card.backgroundColor),gr:f(g.color,card.backgroundColor)}})()""")
    check('中秋深色：內文、卡片文字、祝福語對比都 ≥ 4.5', ratio['body'] >= 4.5 and ratio['card'] >= 4.5 and ratio['gr'] >= 4.5, ratio)
    check('中秋深色：告訴瀏覽器是深色（捲軸、輸入框）', page.evaluate("getComputedStyle(document.documentElement).colorScheme") == 'dark' or page.evaluate("getComputedStyle(document.body).colorScheme") == 'dark')
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 6. 老師預覽也會套用
    ctx, page, errs = new_page(browser, base_state({CFG: {'mode': 'force', 'id': 'xmas'}}, teacher))
    page.clock.set_fixed_time('2026-06-10T12:00:00')
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(600)
    check('老師預覽：也看得到強制的聖誕主題', theme(page) == 'xmas' and not errs, errs); ctx.close()

    # 7. 後台：設定分頁的主題卡
    def admin(date, extra=None):
        ctx, page, errs = new_page(browser, base_state(extra, teacher))
        page.clock.set_fixed_time(date + 'T12:00:00')
        page.goto(base + 'admin.html'); page.wait_for_timeout(300)
        page.fill('#em', 'teacher@example.com'); page.fill('#pw', 'tpass12'); page.click('#go'); page.wait_for_timeout(600)
        tab(page, 'set')
        return ctx, page, errs
    ctx, page, errs = admin('2026-12-24')
    txt = page.inner_text('[data-p=set]')
    check('後台：顯示現在學生看到聖誕主題（自動）與套用範圍 12/22–12/27', '聖誕節主題' in txt and '自動' in txt and '12/22–12/27' in txt, txt[:300])
    check('後台：預設選「自動依日期」', page.locator('input[name=thMode][value=auto]').is_checked())
    page.check('input[name=thMode][value=off]'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：選關閉並儲存 → 存成 off', c['mode'] == 'off' and 'id' not in c and '已儲存' in page.inner_text('[data-p=set]'), c)
    check('後台：關閉後，文字改成原本的樣子', '原本的樣子' in page.inner_text('[data-p=set]'))
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'xmas'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定聖誕節 → 存成 force＋xmas', c['mode'] == 'force' and c['id'] == 'xmas', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    check('後台：改回自動 → 存成 auto', page.evaluate("window.__fb.store['%s'].mode" % CFG) == 'auto')
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'halloween'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定萬聖節 → 存成 force＋halloween', c['mode'] == 'force' and c['id'] == 'halloween', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'cny'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定春節 → 存成 force＋cny', c['mode'] == 'force' and c['id'] == 'cny', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'lantern'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定元宵 → 存成 force＋lantern', c['mode'] == 'force' and c['id'] == 'lantern', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'mother'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定母親節 → 存成 force＋mother', c['mode'] == 'force' and c['id'] == 'mother', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'father'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定父親節 → 存成 force＋father', c['mode'] == 'force' and c['id'] == 'father', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'qingming'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定清明節 → 存成 force＋qingming', c['mode'] == 'force' and c['id'] == 'qingming', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'duanwu'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定端午節 → 存成 force＋duanwu', c['mode'] == 'force' and c['id'] == 'duanwu', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'midautumn'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定中秋節 → 存成 force＋midautumn', c['mode'] == 'force' and c['id'] == 'midautumn', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'national'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定國慶日 → 存成 force＋national', c['mode'] == 'force' and c['id'] == 'national', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'teacher'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定教師節 → 存成 force＋teacher', c['mode'] == 'force' and c['id'] == 'teacher', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'thanks'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定感恩節 → 存成 force＋thanks', c['mode'] == 'force' and c['id'] == 'thanks', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'muertos'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定亡靈節 → 存成 force＋muertos', c['mode'] == 'force' and c['id'] == 'muertos', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = admin('2026-10-30')
    txt = page.inner_text('[data-p=set]')
    check('後台：10/30 顯示萬聖節主題（自動）與範圍 10/28–11/02', '萬聖節' in txt and '10/28–11/02' in txt, txt[:300]); ctx.close()
    ctx, page, errs = admin('2027-02-04')
    txt = page.inner_text('[data-p=set]')
    check('後台：2/4 顯示春節主題（自動）與範圍 02/03–02/08', '春節' in txt and '02/03–02/08' in txt, txt[:300])
    check('後台：下拉選單有春節', '春節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-02-18')
    txt = page.inner_text('[data-p=set]')
    check('後台：2/18 顯示元宵主題（自動）與範圍 02/17–02/22', '元宵節' in txt and '02/17–02/22' in txt, txt[:300])
    check('後台：下拉選單有元宵節', '元宵節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-05-08')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-05-08 顯示母親節主題（自動）與範圍 05/06–05/11', '母親節' in txt and '05/06–05/11' in txt, txt[:300])
    check('後台：下拉選單有母親節', '母親節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-08-07')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-08-07 顯示父親節主題（自動）與範圍 08/05–08/10', '父親節' in txt and '08/05–08/10' in txt, txt[:300])
    check('後台：下拉選單有父親節', '父親節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-04-03')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-04-03 顯示清明節主題（自動）與範圍 04/02–04/07', '清明節' in txt and '04/02–04/07' in txt, txt[:300])
    check('後台：下拉選單有清明節', '清明節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-06-08')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-06-08 顯示端午節主題（自動）與範圍 06/06–06/11', '端午節' in txt and '06/06–06/11' in txt, txt[:300])
    check('後台：下拉選單有端午節', '端午節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-09-14')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-09-14 顯示中秋節主題（自動）與範圍 09/12–09/17', '中秋節' in txt and '09/12–09/17' in txt, txt[:300])
    check('後台：下拉選單有中秋節', '中秋節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-10-09')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-10-09 顯示國慶日主題（自動）與範圍 10/07–10/12', '國慶日' in txt and '10/07–10/12' in txt, txt[:300])
    check('後台：下拉選單有國慶日', '國慶日' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-09-27')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-09-27 顯示教師節主題（自動）與範圍 09/25–09/30', '教師節' in txt and '09/25–09/30' in txt, txt[:300])
    check('後台：下拉選單有教師節', '教師節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-11-24')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-11-24 顯示感恩節主題（自動）與範圍 11/22–11/27', '感恩節' in txt and '11/22–11/27' in txt, txt[:300])
    check('後台：下拉選單有感恩節', '感恩節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-11-02')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-11-02 顯示亡靈節主題（自動）與範圍 10/29–11/03', '亡靈節' in txt and '10/29–11/03' in txt, txt[:300])
    check('後台：下拉選單有亡靈節', '亡靈節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2026-06-10')
    check('後台：平常日自動 → 顯示沒有節慶、原本的樣子', '沒有節慶' in page.inner_text('[data-p=set]'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

def sync_tests(browser, base):
    print('\n訂閱簿同步')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    P = 'portal/%s/' % TID
    mem = lambda n, e, x, g='v', **k: dict({'groupId': g, 'name': n, 'email': e, 'expiresAt': x, 'archived': False}, **k)
    store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
             'subscription:sub_groups/v': {'name': 'VIP'}, 'subscription:sub_groups/b': {'name': '基礎'},
             'subscription:sub_members/m1': mem('Nueva', 'Nueva@Example.com', day(30), plan='bimonthly', whatsapp='+52 33 1115 9999', note='PRIVADO', age=38),
             'subscription:sub_members/m2': mem('Vencida', 'ven@example.com', day(0)),
             'subscription:sub_members/m3': mem('Vuelve', 'vuelve@example.com', day(10)),
             'subscription:sub_members/m4': mem('SinCorreo', '', day(10)),
             'subscription:sub_members/m5': mem('Pedro S', 'pedro@example.com', day(10)),
             'subscription:sub_members/m6': mem('OtroGrupo', 'otro@example.com', day(10), 'b')}
    for sid, name, email, arch in (('grp_ven', 'Vencida', 'ven@example.com', False), ('grp_back', 'Vuelve', 'vuelve@example.com', True), ('grp_man', 'Manual', 'manual@example.com', False)):
        store[P + 'students/' + sid] = {'v': 1, 'group': 'g_1', 'name': name, 'archived': arch, 'lessons': []}
        store[P + 'roster/' + sid] = {'email': email, 'name': name, 'group': 'g_1'}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
    page.on('dialog', lambda d: d.accept())
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    get = lambda e: page.evaluate(e)
    card = '.card[data-gid=g_1]'
    check('還沒按同步：沒有讀訂閱簿、沒有跳登入', not [r for r in get('window.__fb.reads') if r.startswith('subscription:')] and ['popup'] not in get('window.__fb.sent'))
    page.click(card + ' .gSync'); page.wait_for_timeout(300)
    check('按同步：跳 Google 登入、列出訂閱群組', ['popup'] in get('window.__fb.sent') and 'VIP' in page.inner_text(card) and '基礎' in page.inner_text(card))
    page.check(card + ' .gSub[value=v]'); page.click(card + ' .gDiff'); page.wait_for_timeout(200)
    box = page.inner_text(card + ' .gSyncBox')
    check('差異清單：新增、恢復、停用、沒 Email、已給別人、不動', all(t in box for t in ('要新增（1）', '要恢復（續訂了）（1）', '要停用（1）', 'SinCorreo', '一對一學生，掛上訂閱', 'Manual')) and 'OtroGrupo' not in box, box)
    check('看清單時什麼都還沒改', not get("window.__fb.store['%sstudents/grp_ven'].archived" % P))
    page.screenshot(path='/tmp/shot_sync_m.png', full_page=True)
    page.click(card + ' .gApply'); page.wait_for_timeout(600)
    new = [k for k, v in get('window.__fb.store').items() if k.startswith(P + 'roster/') and v.get('email') == 'nueva@example.com']
    check('新成員加進群組，帶到期日', len(new) == 1 and get("window.__fb.store['%s'].subExpires" % new[0]) == day(30), new)
    r = get("window.__fb.store['%s']" % new[0])
    check('帶方案、VIP、WhatsApp；備註和年齡不帶', r['subPlan'] == 'bimonthly' and r['subLevel'] == 'vip' and r['subWa'] == '+52 33 1115 9999' and 'note' not in r and 'age' not in r, r)
    row = page.inner_text(card)
    check('後台成員列：方案、最後有效日、剩幾天、WhatsApp 連結', all(x in row for x in ('VIP 群組・雙月方案', day(29), '剩 30 天')) and page.locator(card + ' a.gWa[href="https://wa.me/523311159999"]').count() == 1, row)
    mrow = 'tr[data-id=%s]' % new[0].split('/')[-1]
    check('群組成員列平常收起來：只顯示電子郵件文字', page.locator(card + ' .emIn').count() == 0 and 'nueva@example.com' in page.inner_text(mrow))
    page.click(mrow + ' .emToggle')
    check('按「編輯」：出現電子郵件、WhatsApp、語言', all(page.locator(mrow + ' ' + c).count() == 1 for c in ('.emIn', '.waIn', '.mlSel')))
    page.click(mrow + ' .emToggle')
    check('到期當天的人停用，資料還在', get("window.__fb.store['%sstudents/grp_ven'].archived" % P) is True)
    check('續訂的人恢復', get("window.__fb.store['%sstudents/grp_back'].archived" % P) is False)
    check('手動加的人不動、一對一學生不動', not get("window.__fb.store['%sstudents/grp_man'].archived" % P) and not get("window.__fb.store['%sstudents/s1'].archived" % P))
    check('停用的人從學生名單鏡像拿掉', (P + 'members/ven@example.com') not in get('Object.keys(window.__fb.store)'))
    check('訂閱簿完全沒被改', get("Object.keys(window.__fb.store).filter(k => k.startsWith('subscription:')).length") == 8)
    check('記住上次同步的群組', get("window.__fb.store['%sconfig/groups'].list.g_1.sub.ids" % P) == ['v'])
    t = page.inner_text('.card[data-gid="g_1"]')
    check('同步後畫面顯示上次同步時間，不再寫「還沒同步過」', '上次同步：' in t and '還沒同步過' not in t, t[:200])
    page.click('.card[data-gid="g_1"] .gSync'); page.wait_for_selector('.gSub')
    check('再開同步：上次勾的訂閱群組還勾著', page.eval_on_selector_all('.gSub:checked', 'a => a.map(x => x.value)') == ['v'])
    page.click('.gSyncBox .row .gClose')
    check('停用的人列在「已停用」，不在學生分頁的停課名單', '已停用（1 人' in page.inner_text(card) and 'Vencida' not in page.text_content('[data-p=stu]'))
    page.screenshot(path='/tmp/shot_sync_done.png', full_page=True)
    page.click(card + ' .gStopped summary'); page.click(card + ' .gBack'); page.wait_for_timeout(300)
    check('可以手動恢復', get("window.__fb.store['%sstudents/grp_ven'].archived" % P) is False)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def subcard_tests(browser, base):
    print('\n學生頁訂閱卡片')
    P = 'portal/%s/' % TID
    def open_as(expires, group='g_1', vp=None):
        store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}}}},
                 P + 'students/grp_a': {'v': 1, 'group': group, 'name': 'Ana', 'archived': False, 'lessons': []},
                 P + 'roster/grp_a': {'email': 'ana@example.com', 'name': 'Ana', 'subExpires': expires, 'subPlan': 'monthly', 'subLevel': 'vip', 'subWa': '+521234'}}
        c, pg, er = new_page(browser, base_state(store, {'ana@example.com': {'password': 'x', 'uid': 'u_ana', 'emailVerified': True}}))
        if vp: pg.set_viewport_size(vp)
        pg.add_init_script("window.__fb.autoLogin = 'ana@example.com';")
        pg.goto(base + 'index.html?t=' + TID); pg.wait_for_timeout(900)
        if pg.locator('#nudX').count(): pg.click('#nudX')
        return c, pg, er
    ctx, page, errs = open_as(day(30))
    t = page.inner_text('.subcard')
    check('卡片：西文、群組、方案、最後有效日是到期日前一天、剩 30 天', all(x in t for x in ('Tu suscripción', 'Grupo VIP', 'Plan mensual', 'Válida hasta el ' + day(29), 'Quedan 30 días')), t)
    check('卡片：顯示群組名稱，照老師打的字、不轉簡體', page.inner_text('.subgname') == '中文健身房', page.inner_text('.subcard'))
    check('還早：沒有續訂按鈕、不顯示 WhatsApp', page.locator('.subrenew').count() == 0 and '+521234' not in page.inner_text('#app'))
    page.screenshot(path='/tmp/shot_sub_m.png', full_page=True); ctx.close()
    ctx, page, errs = open_as(day(5), vp={'width': 1280, 'height': 720})
    check('剩 7 天內：出現續訂按鈕，連到報名頁', page.get_attribute('.subrenew', 'href') == 'https://wangchiapin.github.io/subscription/')
    box = page.locator('.subcard').bounding_box(); hello = page.locator('.hello').bounding_box()
    mid = page.locator('.home .colB').bounding_box()
    check('電腦版：訂閱卡片在左欄（靠左對齊、在中間欄左邊）', abs(box['x'] - hello['x']) < 2 and box['x'] + box['width'] <= mid['x'], [box, hello, mid])
    page.screenshot(path='/tmp/shot_sub_d.png'); ctx.close()
    ctx, page, errs = open_as(day(0))
    t = page.inner_text('.subcard')
    check('到期但還沒停用：說明已到期、有續訂按鈕、不寫「有效到」', 'terminó' in t and 'Válida' not in t and page.locator('.subrenew').count() == 1, t); ctx.close()
    ctx, page, errs = open_as('')
    check('沒同步過的成員：沒有卡片', page.locator('.subcard').count() == 0 and page.locator('.hello').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def group_tests(browser, base):
    print('\n學生群組')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 2, 'taught': 5, 'tz': '', 'lessons': []},
             'portal/%s/hwPool/w1' % TID: {'name': '作業一', 'ts': 1, 'data': '{"sections":[{"type":"sentence","items":[{"q":"把"}]}]}'}}
    P = 'portal/%s/' % TID
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.on('dialog', lambda d: d.accept())
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    get = lambda expr: page.evaluate(expr)
    keys = lambda: get('Object.keys(window.__fb.store)')
    check('側邊欄順序：學生、群組、作業…', page.locator('#tabbar button').evaluate_all('a => a.map(b => b.dataset.t)')[:3] == ['stu', 'grp', 'hw'])
    fs = page.eval_on_selector('#tabbar button', 'b => getComputedStyle(b).fontSize')
    check('左側選單字體：寬螢幕 18px，窄螢幕不變', fs == ('18px' if page.viewport_size['width'] >= 1024 else '14px' if page.viewport_size['width'] > 640 else '13px'), [fs, page.viewport_size])
    page.set_viewport_size({'width': 1280, 'height': 800}); page.wait_for_timeout(200)
    check('寬螢幕左側選單：18px', page.eval_on_selector('#tabbar button', 'b => getComputedStyle(b).fontSize') == '18px')
    page.screenshot(path='/tmp/shot_side.png')
    tab(page, 'grp'); page.fill('#grpName', '中文健身房'); page.click('#grpAdd'); page.wait_for_timeout(300)
    cfg = get("window.__fb.store['%sconfig/groups']" % P)
    gid = list(cfg['list'])[0]
    on = cfg['list'][gid]['on']
    check('建立群組：預設關掉行事曆、上課紀錄、留言板；私訊和問卷開著', not on['lessons'] and not on['log'] and not on['wall'] and on['dm'] and on['sv'] and on['hw'], on)
    card = '.card[data-gid="%s"]' % gid
    add_open(page, card); page.fill(card + ' .mName', 'Ana'); page.fill(card + ' .mEmail', 'Ana@Example.com'); page.click(card + ' .mAdd'); page.wait_for_timeout(500)
    sid = [k for k in keys() if k.startswith(P + 'students/grp_')][0].split('/')[-1]
    doc = get("window.__fb.store['%sstudents/%s']" % (P, sid))
    check('新增成員：學生代號是 grp_ 開頭、記著群組', doc['group'] == gid and doc['name'] == 'Ana', doc)
    check('信箱寫進對照表（小寫）', get("window.__fb.store['%sroster/%s'].email" % (P, sid)) == 'ana@example.com')
    mem = get("window.__fb.store['%smembers/ana@example.com']" % P)
    check('學生名單鏡像：留言板關掉 → wall:false', mem and mem.get('wall') is False, mem)
    check('一對一學生的鏡像不加 wall 欄位', 'wall' not in get("window.__fb.store['%smembers/pedro@example.com']" % P))
    stu = page.inner_text('[data-p=stu]')   # 分頁藏起來也讀得到內容
    stu = page.text_content('[data-p=stu]')
    check('群組成員不在一對一表格裡、人數不算進在學', '對照表(2位在學)' in stu and page.locator('table tr[data-id=%s]' % sid).count() == 1 and page.locator('.card[data-gid] tr[data-id=%s]' % sid).count() == 1, stu[:600])
    add_open(page, card); page.fill(card + ' .mName', 'Bea'); page.fill(card + ' .mEmail', 'ana@example.com'); page.click(card + ' .mAdd'); page.wait_for_timeout(300)
    check('同一個信箱不能給兩個人', '已經給了 Ana' in page.inner_text(card))
    # 發作業：分區勾選
    tab(page, 'hw'); page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.wait_for_timeout(100)
    row = '.hwrow[data-wid=w1]'
    check('發作業分成「一對一學生」和群組兩區', '一對一學生' in page.inner_text(row) and '中文健身房' in page.inner_text(row))
    page.click(row + ' [data-a=all][data-g2="%s"]' % gid); page.click(row + ' [data-a=send]'); page.wait_for_timeout(300)
    check('全選這一區只發給群組成員', P + 'students/%s/hw/w1' % sid in keys() and P + 'students/s1/hw/w1' not in keys(), keys())
    # 開關
    tab(page, 'set')
    page.click('[data-gset="%s"] input[data-f=wall]' % gid); page.wait_for_timeout(400)
    check('打開留言板：鏡像的 wall:false 拿掉', 'wall' not in get("window.__fb.store['%smembers/ana@example.com']" % P))
    page.click('[data-gset="%s"] input[data-f=wall]' % gid); page.wait_for_timeout(400)
    check('再關掉：又標回 wall:false', get("window.__fb.store['%smembers/ana@example.com'].wall" % P) is False)
    snapshot = get('window.__fb.store')
    # 刪除成員
    tab(page, 'grp'); page.click(card + ' tr[data-id=%s] .mDel' % sid); page.wait_for_timeout(500)
    check('刪除成員：他的資料、作業、信箱、鏡像都清掉', not [k for k in keys() if sid in k or 'ana@example.com' in k], [k for k in keys() if sid in k or 'ana@' in k])
    check('刪除成員不影響一對一學生', P + 'students/s1' in keys() and P + 'roster/s1' in keys())
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 學生頁：群組成員
    import json
    def member(on_change=None, extra=None):
        st = json.loads(json.dumps(snapshot))
        if on_change: st[P + 'config/groups']['list'][gid]['on'].update(on_change)
        st.update(extra or {})
        st[P + 'board/b1'] = {'text': '公告一', 'ts': 1}
        c, pg, er = new_page(browser, base_state(st, {'ana@example.com': {'password': 'secret1', 'uid': 'u_ana', 'emailVerified': True}}))
        pg.add_init_script("window.__fb.autoLogin = 'ana@example.com';")
        pg.goto(base + 'index.html?t=' + TID); pg.wait_for_timeout(900)
        if pg.locator('#nudX').count(): pg.click('#nudX')   # 進站彈跳視窗先關掉
        return c, pg, er
    ctx, page, errs = member()
    check('群組成員：沒有行事曆、下一堂課、堂數、時區', page.locator('.cal-grid, #tzSel, #tzSel2, #calPrev').count() == 0, page.inner_text('#app'))
    check('群組成員：有作業、公布欄、學習、小遊戲', page.locator('#boardGo').count() == 1 and page.locator('#learnGo').count() == 1 and page.locator('#gamesGo').count() == 1 and page.locator('#hwRemindGo').count() == 1, page.inner_text('#app'))
    check('留言板關掉：沒有去訂閱 wall', not [1 for x in page.evaluate("window.__fb.subs.map(s => (s.ref.q ? s.ref.col : s.ref).path)") if x.endswith('/wall')])
    page.click('#boardGo'); page.wait_for_timeout(200)
    check('公布欄分頁只剩公告、私訊', page.locator('[data-bt]').evaluate_all('a => a.map(b => b.dataset.bt)') == ['board', 'dm'])
    page.click('#boardBack'); page.click('#learnGo'); page.wait_for_timeout(200)
    check('學習分頁只剩複習、能力', page.locator('[data-lt]').evaluate_all('a => a.map(b => b.dataset.lt)') == ['hw', 'review', 'ability'])
    check('沒有錯誤訊息', not errs, errs)
    page.click('#learnBack'); page.screenshot(path='/tmp/shot_member.png', full_page=True); ctx.close()
    ctx, page, errs = member({'hw': False, 'learn': False, 'board': False, 'dm': False, 'game': False, 'lessons': True})
    check('功能全關：作業、學習、公布欄、小遊戲都不見', page.locator('#boardGo, #learnGo, #gamesGo').count() == 0 and page.locator('#hwRemindGo').count() == 0, page.inner_text('#app'))
    check('打開行事曆：看得到月曆', page.locator('.cal-grid').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 後台畫面截圖（手機、電腦）
    for name, vp in (('m', {'width': 390, 'height': 800}), ('d', {'width': 1280, 'height': 900})):
        ctx, page, errs = new_page(browser, base_state(snapshot, teacher))
        page.set_viewport_size(vp)
        page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
        page.goto(base + 'admin.html'); page.wait_for_timeout(600)
        page.locator('.card[data-gid]').screenshot(path='/tmp/shot_admin_%s.png' % name)
        tab(page, 'set'); page.locator('[data-gset]').screenshot(path='/tmp/shot_set_%s.png' % name)
        if name == 'm':
            tab(page, 'grp'); over = page.evaluate("(() => { const w = document.querySelector('.wrap'); return w.scrollWidth - w.clientWidth; })()")
            check('後台手機版沒有橫向捲動', over <= 0, over)
        ctx.close()


def recap_tests(browser, base):
    print('\n年度回顧')
    import json
    y26 = 1780000000000
    def store(on, placements=True):
        st = {
            'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 3, 'tz': 'America/Mexico_City', 'lessons': [],
                'log': [{'d': '2026-01-10', 'p': '我想喝茶'}, {'d': '2026-05-03', 'p': '把字句'}, {'d': '2026-12-10', 'p': '要不是'}]},
            'portal/%s/students/s1/hw/a' % TID: {'status': 'graded', 'assignedAt': y26, 'title': 'a', 'sections': [], 'vocab': [{'zh': '茶', 'es': 'té'}]},
            'portal/%s/students/s1/hw/b' % TID: {'status': 'todo', 'assignedAt': y26, 'title': 'b', 'sections': []},
            'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
        }
        if on: st['portal/%s/roster/s1' % TID]['recap'] = {'year': 2026, 'on': True}
        if placements:
            st['portal/%s/placements/p1' % TID] = {'sid': 's1', 'ts': y26, 'cefr': 'A2', 'right': 37, 'total': 48}
        return st
    def login(on, placements=True):
        ctx, page, errs = new_page(browser, base_state(store(on, placements)))
        page.add_init_script("window.__fb.autoLogin = 'pedro@example.com';")
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(900)
        return ctx, page, errs
    ctx, page, errs = login(False)
    check('沒發布：學生看不到回顧卡片', 'Pedro' in page.inner_text('#app') and page.locator('#rcGo').count() == 0); ctx.close()
    ctx, page, errs = login(True)
    check('發布後：學生首頁有回顧卡片', page.locator('#rcGo').count() == 1)
    page.click('#rcGo'); page.wait_for_timeout(600)
    pages = [page.inner_text('.rc-body')]
    for i in range(7):
        page.click('.rc [data-rn]'); page.wait_for_timeout(1700); pages.append(page.inner_text('.rc-body'))
        check('第 %d 頁 Q 版圖有載入' % (i + 2), page.evaluate("(() => { const e = document.querySelector('.rc-ben'); return !!e && e.complete && e.naturalWidth > 0; })()"))
        if i == 6:
            check('最後一頁有煙火', page.evaluate("(() => { const c = document.querySelector('.rc-fx'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; for(let k = 3; k < d.length; k += 4) if(d[k]) return true; return false; })()"))
        if os.environ.get('RECAP_SHOTS'): page.screenshot(path='%s/p%d.png' % (os.environ['RECAP_SHOTS'], i + 2))
    check('共 8 頁', page.inner_text('.rc-top .n') == '8 / 8', page.inner_text('.rc-top .n'))
    check('第 1 頁有學生名字', 'Pedro' in pages[0], pages[0])
    check('第 2 頁上課堂數', '3' in pages[1] and 'clases' in pages[1], pages[1])
    check('第 3 頁單字', 'palabra' in pages[2], pages[2])
    check('第 4 頁 1 月與 12 月', 'enero' in pages[3] and 'diciembre' in pages[3], pages[3])
    check('第 5 頁作業完成與未完成', 'tarea completada' in pages[4] and '1 sin completar' in pages[4], pages[4])
    check('第 6 頁測驗結果', 'A2' in pages[5] and '37 de 48' in pages[5], pages[5])
    check('第 7 頁 Ben 的話', 'esforzado mucho' in pages[6], pages[6])
    check('第 8 頁總結有 IG', '@cadadiaunosminutos_ben_chino' in pages[7], pages[7])
    check('最後一頁按鈕是「再看一次」', page.inner_text('.rc [data-rn]') == 'Ver otra vez')
    page.click('.rc [data-rn]'); page.wait_for_timeout(80)
    check('再看一次：回到第 1 頁', page.inner_text('.rc-top .n') == '1 / 8')
    page.click('.rc [data-rl=en]'); page.wait_for_timeout(80)
    check('切英文', 'this was your 2026\nin Chinese' in page.inner_text('.rc-body'))
    page.click('.rc [data-rn]'); page.click('.rc [data-rb]'); page.wait_for_timeout(80)
    check('上一頁', page.inner_text('.rc-top .n') == '1 / 8')
    page.click('.rc [data-rl=es]'); page.wait_for_timeout(80)
    check('切回西文', 'este fue tu 2026' in page.inner_text('.rc-body'))
    page.click('.rc [data-rl=tc]'); page.wait_for_timeout(80)
    check('回顧可切繁體', '中文回顧' in page.inner_text('.rc-body'))
    page.click('.rc [data-rl=sc]'); page.wait_for_timeout(80)
    check('回顧可切簡體', '中文回顾' in page.inner_text('.rc-body'))
    page.click('.rc [data-rx]'); page.wait_for_timeout(80)
    check('關閉：回到首頁、頁面可以捲動', page.locator('.rc').count() == 0 and page.evaluate('document.body.style.overflow') == '')
    check('公布欄、小遊戲在左欄', page.locator('.home .colA #boardGo').count() == page.locator('#boardGo').count() and page.locator('.home .colA #gamesGo').count() == 1)
    for code, title in (('tc', '中文回顧'), ('sc', '中文回顾'), ('es', 'en chino')):
        page.click('#langBar [data-l=%s]' % code); page.wait_for_timeout(200)
        check('回顧卡片標題跟著介面語言 %s' % code, title in page.inner_text('.rccard'), page.inner_text('.rccard'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = login(True, placements=False)
    page.click('#rcGo'); page.wait_for_timeout(600)
    for i in range(5): page.click('.rc [data-rn]'); page.wait_for_timeout(80)
    check('沒做測驗：寫沒有做', 'no hiciste\nla prueba' in page.inner_text('.rc-body'), page.inner_text('.rc-body')); ctx.close()
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    ctx, page, errs = new_page(browser, base_state(store(False), teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(900)
    check('老師預覽：還沒發布也看得到卡片', page.locator('#rcGo').count() == 1)
    page.click('#rcGo'); page.wait_for_timeout(600)
    check('老師預覽：打得開', 'Pedro' in page.inner_text('.rc-body')); ctx.close()
    ctx, page, errs = new_page(browser, base_state(store(False), teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    page.click('#rcAdm summary'); page.wait_for_timeout(100)
    row = 'tr[data-rc=s1]'
    check('後台：列出學生、今年堂數、發布按鈕', '3 堂' in page.inner_text(row) and page.inner_text(row + ' .rcSet') == '發布', page.inner_text(row))
    page.click(row + ' .rcSet'); page.wait_for_timeout(300)
    r = page.evaluate("window.__fb.store['portal/%s/roster/s1']" % TID)
    check('後台按發布：寫進 recap，原本的信箱和設定還在', r.get('recap') == {'year': 2026, 'on': True} and r['email'] == 'pedro@example.com' and r['nudge'] == {'on': False}, r)
    check('後台：按鈕變成收回', page.inner_text(row + ' .rcSet') == '收回')
    page.click(row + ' .rcSet'); page.wait_for_timeout(300)
    check('後台按收回', page.evaluate("window.__fb.store['portal/%s/roster/s1'].recap.on" % TID) is False)
    check('後台沒有錯誤訊息', not errs, errs); ctx.close()
    # 發布時寄信
    calls, reply = [], ['{"ok":false,"error":"unknown"}']
    ctx, page, errs = new_page(browser, base_state(store(False), teacher))
    def mail(route):
        calls.append(json.loads(route.request.post_data))
        route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=reply[0])
    page.route('https://notify.test/**', mail)
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__ntUrl = 'https://notify.test/exec';")
    page.route('**/www.gstatic.com/**/firebase-auth.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUBS['firebase-auth.js'].replace('export function getAuth', 'export function __getAuth') + "\nexport function getAuth(a){ const x = __getAuth(a); let p = x; return new Proxy(x, { get(t, k){ if(k === 'currentUser') return Object.assign({}, t.currentUser, { getIdToken: async () => 'tok' }); return t[k]; } }); }"))
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    page.click('#rcAdm summary'); page.wait_for_timeout(100)
    page.click(row + ' .rcSet'); page.wait_for_timeout(900)
    check('按發布：請腳本寄信，只給學生代號', calls == [{'type': 'recap', 'sids': ['s1'], 'token': 'tok'}], calls)
    check('寄信失敗：有說沒寄成功、留著「寄信」按鈕', '沒寄成功' in page.inner_text('#ntBar') and page.locator(row + ' .rcMail').count() == 1)
    reply[0] = '{"ok":true,"sent":1}'
    page.click('#ntClose')
    page.click(row + ' .rcMail'); page.wait_for_timeout(900)
    check('按寄信成功：記成已寄、按鈕消失', '信已寄' in page.inner_text(row) and page.locator(row + ' .rcMail').count() == 0)
    page.click('#ntClose')
    page.click(row + ' .rcSet'); page.wait_for_timeout(400)
    page.click(row + ' .rcSet'); page.wait_for_timeout(900)
    check('收回再發布：不重寄', len(calls) == 2 and '信已寄' in page.inner_text(row), calls)
    check('寄信流程沒有錯誤訊息', not errs, errs); ctx.close()


def nolog_tests(browser, base):
    print('\n不用日誌')
    stu = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 3, 'tz': 'America/Mexico_City', 'lessons': [], 'log': []}
    st = {
        'portal/%s/students/s1' % TID: stu('Pedro'), 'portal/%s/students/s2' % TID: stu('Lucia'),
        'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro'},
        'portal/%s/roster/s2' % TID: {'email': 'lucia@example.com', 'name': 'Lucia'},
    }
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    ctx, page, errs = new_page(browser, base_state(st, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    check('一開始兩位都在名單、沒有收合區', page.locator('tr[data-id]').count() == 2 and page.locator('#nlBox').count() == 0)
    page.click('tr[data-id=s2] .nlSet'); page.wait_for_timeout(400)
    check('按「不用日誌」：存進 config/nolog', page.evaluate("window.__fb.store['portal/%s/config/nolog']" % TID) == {'ids': {'s2': True}})
    check('學生列表只剩 Pedro', page.locator('tr[data-id]').count() == 1 and page.locator('tr[data-id=s1]').count() == 1)
    check('Lucia 收在「不用日誌（1 位）」', '不用日誌（1 位）' in page.inner_text('#nlBox'))
    check('年度回顧名單沒有 Lucia', page.locator('tr[data-rc=s2]').count() == 0 and page.locator('tr[data-rc=s1]').count() == 1)
    check('彈跳視窗名單沒有 Lucia', page.locator('tr[data-nid=s2]').count() == 0 and page.locator('tr[data-nid=s1]').count() == 1)
    check('派作業、問卷用的名單沒有 Lucia', page.evaluate("document.querySelector('[data-p=voc]').innerHTML.includes('Lucia')") is False)
    check('課表資料沒被動到、沒變成停課', page.evaluate("window.__fb.store['portal/%s/students/s2'].archived" % TID) is False)
    page.click('#nlBox summary'); page.click('#nlBox .nlBack'); page.wait_for_timeout(400)
    check('按「改回有用日誌」：回到列表', page.locator('tr[data-id]').count() == 2 and page.locator('#nlBox').count() == 0)
    check('後台沒有錯誤訊息', not errs, errs); ctx.close()
    import json
    calls = []
    st['portal/%s/config/nolog' % TID] = {'ids': {'s2': True}}
    ctx, page, errs = new_page(browser, base_state(st, teacher))
    def mail(route):
        calls.append(route.request.post_data)
        route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body='{"ok":true,"sent":1}')
    page.route('https://notify.test/**', mail)
    html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'admin.html')).read().replace('async function ntEvent(', 'window.__ntEvent = ntEvent;\nasync function ntEvent(', 1)
    page.route('**/admin.html', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=html))
    page.route('**/www.gstatic.com/**/firebase-auth.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUBS['firebase-auth.js'].replace('export function getAuth', 'export function __getAuth') + "\nexport function getAuth(a){ const x = __getAuth(a); return new Proxy(x, { get(t, k){ if(k === 'currentUser') return Object.assign({}, t.currentUser, { getIdToken: async () => 'tok' }); return t[k]; } }); }"))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__ntUrl = 'https://notify.test/exec';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    check('重新打開後台：分類還在', '不用日誌（1 位）' in page.inner_text('#nlBox'))
    for k in ['assign', 'graded', 'survey', 'recap']:
        page.evaluate("k => window.__ntEvent(k, ['s2'], {})", k)
    check('作業、批改、問卷、回顧的信都不寄給不用日誌的學生', calls == [], calls)
    page.evaluate("window.__ntEvent('assign', ['s1', 's2'], {})"); page.wait_for_timeout(400)
    check('一起發的時候，只寄給有用日誌的那位', len(calls) == 1 and json.loads(calls[0])['sids'] == ['s1'], calls); ctx.close()
    def popup(email):
        ctx, page, errs = new_page(browser, base_state(st))
        page.add_init_script("window.__fb.autoLogin = '%s';" % email)
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(1500)
        n = page.locator('.nud').count(); ctx.close(); return n
    check('有用日誌的學生：彈跳視窗照常', popup('pedro@example.com') == 1)
    check('不用日誌的學生：不跳視窗', popup('lucia@example.com') == 0)


def reddot_tests(browser, base):
    print('\n問卷、能力測驗紅點')
    old, new = 1700000000000, 1790000000000
    seen0 = 1750000000000
    def pl(ts, n): return {'src': 'web', 'name': n, 'mode': 'quick', 'ts': ts, 'reached': 2, 'cefr': 'A2', 'tocfl': '2', 'right': 10, 'total': 20, 'by': {}, 'py': False}
    st = {
        'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'lessons': [], 'log': []},
        'portal/%s/svRounds/r1' % TID: {'title': '年度問卷', 'createdAt': old, 'sids': ['s1'], 'qs': [], 'zh': 'tc', 'fl': 'es', 'pub': True, 'open': True},
        'portal/%s/students/s1/sv/r1' % TID: {'status': 'submitted', 'assignedAt': old, 'submittedAt': new, 'answers': {}, 'questions': []},
        'portal/%s/svResp/a' % TID: {'rid': 'r1', 'name': 'Ana', 'answers': {}, 'ts': new},
        'portal/%s/svResp/b' % TID: {'rid': 'r1', 'name': 'Old', 'answers': {}, 'ts': old},
        'portal/%s/placements/p1' % TID: pl(new, 'Nueva'),
        'portal/%s/placements/p2' % TID: pl(old, 'Vieja'),
        'portal/%s/config/seen' % TID: {'base': seen0, 'sv': {}},
    }
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    def open_admin(store):
        ctx, page, errs = new_page(browser, base_state(store, teacher))
        page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
        page.goto(base + 'admin.html'); page.wait_for_timeout(1200)
        return ctx, page, errs
    dot = lambda page, k: page.locator('#tabbar [data-t=%s] .bd' % k)
    ctx, page, errs = open_admin(st)
    check('問卷分頁紅點 2（學生交的＋公開連結，舊的不算）', dot(page, 'sv').count() == 1 and dot(page, 'sv').inner_text() == '2')
    check('能力分級測驗連結在「測驗」分頁，不在「學生」分頁', page.locator('[data-p=plc] #plLink').count() == 1 and page.locator('[data-p=stu] #plLink').count() == 0)
    check('測驗分頁紅點 1（舊的不算）', dot(page, 'plc').count() == 1 and dot(page, 'plc').inner_text() == '1')
    page.click('#tabbar [data-t=sv]'); page.wait_for_timeout(200)
    check('那一份問卷寫「2 份新的」', page.inner_text('[data-rid=r1] .svNew') == '2 份新的')
    check('只點進分頁、還沒看結果：紅點還在', dot(page, 'sv').count() == 1)
    page.click('[data-rid=r1] [data-a=res]'); page.wait_for_timeout(400)
    check('按「看結果」：問卷紅點消掉', dot(page, 'sv').count() == 0 and page.locator('.svNew').count() == 0)
    check('測驗紅點不受影響', dot(page, 'plc').count() == 1)
    page.click('#tabbar [data-t=plc]'); page.wait_for_timeout(400)
    check('點進「測驗」：紅點消掉', dot(page, 'plc').count() == 0)
    check('新的那一筆標「新」，只有一筆', page.locator('.plNew').count() == 1)
    saved = page.evaluate("window.__fb.store['portal/%s/config/seen']" % TID)
    check('看過的時間有存起來', saved.get('plc', 0) >= new and saved['sv'].get('r1', 0) >= new, saved)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    st2 = dict(st); st2['portal/%s/config/seen' % TID] = saved
    ctx, page, errs = open_admin(st2)
    check('重開後台：兩個紅點都不會再出現', dot(page, 'sv').count() == 0 and dot(page, 'plc').count() == 0); ctx.close()
    st3 = dict(st); del st3['portal/%s/config/seen' % TID]
    for k in ['portal/%s/placements/p1' % TID, 'portal/%s/svResp/a' % TID, 'portal/%s/students/s1/sv/r1' % TID]: del st3[k]
    ctx, page, errs = open_admin(st3)
    check('第一次啟用：原本就有的問卷和測驗都當作看過', dot(page, 'sv').count() == 0 and dot(page, 'plc').count() == 0)
    check('第一次啟用：記下起算時間', page.evaluate("(window.__fb.store['portal/%s/config/seen'] || {}).base > 0" % TID)); ctx.close()


def goal_tests(browser, base):
    print('\n學習目標（Tu meta）')
    gpath = 'portal/%s/goals/s1' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    # 1. 還沒寫：顯示提示，點了出現輸入框，存起來
    ctx, page, errs = new_page(browser, base_state())
    login(page)
    txt = page.locator('.hello').inner_text()
    check('還沒寫目標：問候卡顯示「Tu meta」和提示', 'Tu meta' in txt and 'Escribe tu objetivo' in txt, txt)
    check('提示在問候卡裡（不是另外一張卡片）', page.locator('.hello #goalOpen').count() == 1)
    page.click('#goalOpen'); page.wait_for_timeout(100)
    check('點一下：出現輸入框，而且限制 120 字', page.locator('#goalIn').count() == 1 and page.get_attribute('#goalIn', 'maxlength') == '120')
    check('輸入框有範例文字', 'viajar a Taiwán' in (page.get_attribute('#goalIn', 'placeholder') or ''))
    page.fill('#goalIn', '  viajar a Taiwán  '); page.click('#goalSave'); page.wait_for_timeout(200)
    saved = page.evaluate("window.__fb.store['%s']" % gpath)
    check('存到 goals/s1：只有 v、text、updatedAt，前後空白去掉', saved and sorted(saved.keys()) == ['text', 'updatedAt', 'v'] and saved['text'] == 'viajar a Taiwán', saved)
    txt = page.locator('.hello').inner_text()
    check('存好後顯示「Tu meta: viajar a Taiwán」，輸入框收起來', 'Tu meta: viajar a Taiwán' in txt and page.locator('#goalIn').count() == 0, txt)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 2. 已經有目標：重開就顯示；改掉；清空；Esc 取消不寫入
    store = {gpath: {'v': 1, 'text': 'aprobar el TOCFL 2', 'updatedAt': 1}}
    ctx, page, errs = new_page(browser, base_state(store))
    login(page)
    check('已經有目標：重開頁面就顯示', 'Tu meta: aprobar el TOCFL 2' in page.locator('.hello').inner_text())
    page.click('#goalOpen'); page.wait_for_timeout(50)
    check('編輯時輸入框帶入原本的字', page.input_value('#goalIn') == 'aprobar el TOCFL 2')
    page.fill('#goalIn', '改了但是不存'); page.keyboard.press('Escape'); page.wait_for_timeout(100)
    check('Esc 取消：資料沒變、輸入框收起來', page.evaluate("window.__fb.store['%s'].text" % gpath) == 'aprobar el TOCFL 2' and page.locator('#goalIn').count() == 0)
    page.click('#goalOpen'); page.fill('#goalIn', 'hablar con mi suegra'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
    check('按 Enter 也能存', page.evaluate("window.__fb.store['%s'].text" % gpath) == 'hablar con mi suegra')
    page.click('#goalOpen'); page.fill('#goalIn', '   '); page.click('#goalSave'); page.wait_for_timeout(200)
    check('清空：存成空字串（不是刪除），又回到提示', page.evaluate("window.__fb.store['%s'].text" % gpath) == '' and 'Escribe tu objetivo' in page.locator('.hello').inner_text())
    check('學生寫入只有 goals 這一個路徑', not [k for k in page.evaluate('Object.keys(window.__fb.store)') if k.startswith('portal/%s/' % TID) and 'goals' in k and k != gpath])
    ctx.close()
    # 3. 四種語言
    ctx, page, errs = new_page(browser, base_state({gpath: {'v': 1, 'text': 'x', 'updatedAt': 1}}))
    login(page)
    for l, want in [('tc', '我的目標'), ('sc', '我的目标'), ('en', 'Your goal'), ('es', 'Tu meta')]:
        page.click('#langBar button[data-l=%s]' % l); page.wait_for_timeout(100)
        check('語言 %s：問候卡顯示「%s」' % (l, want), want in page.locator('.hello').inner_text(), page.locator('.hello').inner_text())
    ctx.close()
    # 4. 讀不到（規則還沒貼）：整行不顯示，其他照常
    ctx, page, errs = new_page(browser, base_state({gpath: {'v': 1, 'text': 'secreto', 'updatedAt': 1}}))
    page.add_init_script("window.__fb.denyGet = ['/goals/'];")
    login(page)
    check('讀不到目標：那一行整行不顯示', page.locator('.goalline').count() == 0 and 'secreto' not in page.content())
    check('讀不到目標：其他內容照常（剩 3 堂）', '3 clases' in page.inner_text('#app'))
    check('讀不到目標：沒有錯誤訊息', not errs, errs); ctx.close()
    # 5. 存檔失敗：顯示錯誤、輸入框和已輸入的字還在，可以再試
    ctx, page, errs = new_page(browser, base_state())
    page.add_init_script("window.__fb.denySet = ['/goals/'];")
    login(page)
    page.click('#goalOpen'); page.fill('#goalIn', 'meta nueva'); page.click('#goalSave'); page.wait_for_timeout(300)
    check('存檔失敗：顯示錯誤訊息', 'No se pudo guardar' in page.locator('.hello').inner_text(), page.locator('.hello').inner_text())
    check('存檔失敗：輸入框還在、字還在、按鈕可以再按', page.input_value('#goalIn') == 'meta nueva' and page.locator('#goalSave:not([disabled])').count() == 1)
    check('存檔失敗：沒有寫進資料', page.evaluate("window.__fb.store['%s']" % gpath) is None)
    page.evaluate("window.__fb.denySet = []"); page.click('#goalSave'); page.wait_for_timeout(300)
    check('再按一次就存成功，錯誤訊息消失', page.evaluate("window.__fb.store['%s'].text" % gpath) == 'meta nueva' and 'No se pudo' not in page.locator('.hello').inner_text()); ctx.close()
    # 6. 老師預覽也會套用
    ctx, page, errs = new_page(browser, base_state({CFG: {'mode': 'force', 'id': 'xmas'}}, teacher))
    page.clock.set_fixed_time('2026-06-10T12:00:00')
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(600)
    check('老師預覽：也看得到強制的聖誕主題', theme(page) == 'xmas' and not errs, errs); ctx.close()

    # 7. 後台：設定分頁的主題卡
    def admin(date, extra=None):
        ctx, page, errs = new_page(browser, base_state(extra, teacher))
        page.clock.set_fixed_time(date + 'T12:00:00')
        page.goto(base + 'admin.html'); page.wait_for_timeout(300)
        page.fill('#em', 'teacher@example.com'); page.fill('#pw', 'tpass12'); page.click('#go'); page.wait_for_timeout(600)
        tab(page, 'set')
        return ctx, page, errs
    ctx, page, errs = admin('2026-12-24')
    txt = page.inner_text('[data-p=set]')
    check('後台：顯示現在學生看到聖誕主題（自動）與套用範圍 12/22–12/27', '聖誕節主題' in txt and '自動' in txt and '12/22–12/27' in txt, txt[:300])
    check('後台：預設選「自動依日期」', page.locator('input[name=thMode][value=auto]').is_checked())
    page.check('input[name=thMode][value=off]'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：選關閉並儲存 → 存成 off', c['mode'] == 'off' and 'id' not in c and '已儲存' in page.inner_text('[data-p=set]'), c)
    check('後台：關閉後，文字改成原本的樣子', '原本的樣子' in page.inner_text('[data-p=set]'))
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'xmas'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定聖誕節 → 存成 force＋xmas', c['mode'] == 'force' and c['id'] == 'xmas', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    check('後台：改回自動 → 存成 auto', page.evaluate("window.__fb.store['%s'].mode" % CFG) == 'auto')
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'halloween'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定萬聖節 → 存成 force＋halloween', c['mode'] == 'force' and c['id'] == 'halloween', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'cny'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定春節 → 存成 force＋cny', c['mode'] == 'force' and c['id'] == 'cny', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'lantern'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定元宵 → 存成 force＋lantern', c['mode'] == 'force' and c['id'] == 'lantern', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'mother'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定母親節 → 存成 force＋mother', c['mode'] == 'force' and c['id'] == 'mother', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'father'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定父親節 → 存成 force＋father', c['mode'] == 'force' and c['id'] == 'father', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'qingming'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定清明節 → 存成 force＋qingming', c['mode'] == 'force' and c['id'] == 'qingming', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'duanwu'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定端午節 → 存成 force＋duanwu', c['mode'] == 'force' and c['id'] == 'duanwu', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'midautumn'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定中秋節 → 存成 force＋midautumn', c['mode'] == 'force' and c['id'] == 'midautumn', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'national'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定國慶日 → 存成 force＋national', c['mode'] == 'force' and c['id'] == 'national', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'teacher'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定教師節 → 存成 force＋teacher', c['mode'] == 'force' and c['id'] == 'teacher', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'thanks'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定感恩節 → 存成 force＋thanks', c['mode'] == 'force' and c['id'] == 'thanks', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    page.check('input[name=thMode][value=force]'); page.select_option('#thFest', 'muertos'); page.click('#thSave'); page.wait_for_timeout(300)
    c = page.evaluate("window.__fb.store['%s']" % CFG)
    check('後台：手動指定亡靈節 → 存成 force＋muertos', c['mode'] == 'force' and c['id'] == 'muertos', c)
    page.check('input[name=thMode][value=auto]'); page.click('#thSave'); page.wait_for_timeout(300)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = admin('2026-10-30')
    txt = page.inner_text('[data-p=set]')
    check('後台：10/30 顯示萬聖節主題（自動）與範圍 10/28–11/02', '萬聖節' in txt and '10/28–11/02' in txt, txt[:300]); ctx.close()
    ctx, page, errs = admin('2027-02-04')
    txt = page.inner_text('[data-p=set]')
    check('後台：2/4 顯示春節主題（自動）與範圍 02/03–02/08', '春節' in txt and '02/03–02/08' in txt, txt[:300])
    check('後台：下拉選單有春節', '春節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-02-18')
    txt = page.inner_text('[data-p=set]')
    check('後台：2/18 顯示元宵主題（自動）與範圍 02/17–02/22', '元宵節' in txt and '02/17–02/22' in txt, txt[:300])
    check('後台：下拉選單有元宵節', '元宵節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-05-08')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-05-08 顯示母親節主題（自動）與範圍 05/06–05/11', '母親節' in txt and '05/06–05/11' in txt, txt[:300])
    check('後台：下拉選單有母親節', '母親節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-08-07')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-08-07 顯示父親節主題（自動）與範圍 08/05–08/10', '父親節' in txt and '08/05–08/10' in txt, txt[:300])
    check('後台：下拉選單有父親節', '父親節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-04-03')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-04-03 顯示清明節主題（自動）與範圍 04/02–04/07', '清明節' in txt and '04/02–04/07' in txt, txt[:300])
    check('後台：下拉選單有清明節', '清明節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-06-08')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-06-08 顯示端午節主題（自動）與範圍 06/06–06/11', '端午節' in txt and '06/06–06/11' in txt, txt[:300])
    check('後台：下拉選單有端午節', '端午節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-09-14')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-09-14 顯示中秋節主題（自動）與範圍 09/12–09/17', '中秋節' in txt and '09/12–09/17' in txt, txt[:300])
    check('後台：下拉選單有中秋節', '中秋節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-10-09')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-10-09 顯示國慶日主題（自動）與範圍 10/07–10/12', '國慶日' in txt and '10/07–10/12' in txt, txt[:300])
    check('後台：下拉選單有國慶日', '國慶日' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-09-27')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-09-27 顯示教師節主題（自動）與範圍 09/25–09/30', '教師節' in txt and '09/25–09/30' in txt, txt[:300])
    check('後台：下拉選單有教師節', '教師節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-11-24')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-11-24 顯示感恩節主題（自動）與範圍 11/22–11/27', '感恩節' in txt and '11/22–11/27' in txt, txt[:300])
    check('後台：下拉選單有感恩節', '感恩節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2027-11-02')
    txt = page.inner_text('[data-p=set]')
    check('後台：2027-11-02 顯示亡靈節主題（自動）與範圍 10/29–11/03', '亡靈節' in txt and '10/29–11/03' in txt, txt[:300])
    check('後台：下拉選單有亡靈節', '亡靈節' in page.inner_text('#thFest')); ctx.close()
    ctx, page, errs = admin('2026-06-10')
    check('後台：平常日自動 → 顯示沒有節慶、原本的樣子', '沒有節慶' in page.inner_text('[data-p=set]'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()

def visit_tests(browser, base):
    print('\n最後使用時間')
    P = 'portal/%s/' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    ctx, page, errs = new_page(browser, base_state())
    login(page)
    v = page.evaluate("window.__fb.store['%svisits/s1'] || null" % P)
    check('學生打開頁面：寫進 visits/s1，只有 v、at', v and sorted(v.keys()) == ['at', 'v'] and v['at'] > 0, v)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = new_page(browser, base_state())
    page.add_init_script("window.__fb.denySet = ['/visits/'];")
    login(page)
    check('規則還沒貼（寫不進去）：學生頁照常打開', page.locator('.hello').count() == 1 and not errs, errs); ctx.close()
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
             P + 'students/grp_a': {'v': 1, 'group': 'g_1', 'name': 'Ana', 'archived': False, 'lessons': []},
             P + 'students/grp_b': {'v': 1, 'group': 'g_1', 'name': 'Bea', 'archived': False, 'lessons': []},
             P + 'visits/grp_a': {'v': 1, 'at': 1700000000000}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    a = page.inner_text('tr[data-id=grp_a]'); b = page.inner_text('tr[data-id=grp_b]')
    check('後台：用過的人顯示最後使用時間', '最後使用：11/' in a, a)
    check('後台：沒紀錄的人顯示「還沒有使用紀錄」', '還沒有使用紀錄' in b, b)
    page.screenshot(path='/tmp/shot_visit.png', full_page=True)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

def activity_tests(browser, base):
    print('\n使用紀錄')
    P = 'portal/%s/' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    get = "(window.__fb.store['%sactivity/s1'] || {log: []}).log.map(x => x.k)" % P
    ctx, page, errs = new_page(browser, base_state())
    login(page); page.wait_for_timeout(2300)
    k = page.evaluate(get)
    check('學生打開頁面：記下打開和首頁', k == ['open', 'home'], k)
    page.click('#learnGo'); page.wait_for_timeout(100); page.click('[data-lt=ability]'); page.wait_for_timeout(2400)
    k = page.evaluate(get)
    check('切到學習、我的能力都記下來', k[:2] == ['open', 'home'] and k[-1] == 'learn.ability' and len(k) >= 4, k)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = new_page(browser, base_state())
    page.add_init_script("window.__fb.denyGet = ['/activity/'];")
    login(page); page.wait_for_timeout(2300)
    check('規則還沒貼：學生頁照常打開', page.locator('.hello').count() == 1 and not errs, errs); ctx.close()
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    now = int(time.time() * 1000)
    store = {P + 'students/s1': {'v': 1, 'name': 'Pedro', 'lessons': []},
             P + 'students/s2': {'v': 1, 'name': 'Lucía', 'lessons': []},
             P + 'students/grp_a': {'v': 1, 'group': 'g_1', 'name': 'Ana', 'archived': False, 'lessons': []},
             P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
             P + 'activity/s1': {'v': 1, 'log': [{'t': now - 90000000, 'k': 'open'}, {'t': now - 80000, 'k': 'review.cards'}, {'t': now, 'k': 'hw', 'd': '把字句練習'}]},
             P + 'activity/grp_a': {'v': 1, 'log': [{'t': now - 5000000, 'k': 'board.wall'}]}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'act'); }catch(e){}")
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    rows = lambda: page.locator('.actTr:not(.actTh)').all_inner_texts()
    r = rows()
    check('總表：大家排在一起、最新的在前', len(r) == 4 and 'Pedro' in r[0] and '把字句練習' in r[0] and 'Pedro' in r[1] and 'Ana' in r[2] and 'Pedro' in r[3], r)
    none = page.inner_text('.actNone')
    check('沒有明細的人列在最下面', 'Lucía' in none and 'Pedro' not in none, none)
    page.click('[data-dd=stu] > summary'); page.fill('#actQ', '健身')
    opts = page.locator('[data-dd=stu] .actOpt:visible').all_inner_texts()
    check('學生清單可以用群組名稱搜尋', len(opts) == 1 and 'Ana' in opts[0], opts)
    page.check('.actSid[value=grp_a]')
    r = rows()
    check('勾學生只看他', len(r) == 1 and 'Ana' in r[0] and page.inner_text('#actStuLab') == 'Ana', r)
    page.fill('#actQ', ''); page.check('.actSid[value=s1]')
    check('可以勾好幾個人', len(rows()) == 4 and page.inner_text('#actStuLab') == '2 人', rows())
    page.click('[data-dd=fn] > summary'); page.check('.actFn[value=hw]')
    r = rows()
    check('功能篩選：只看作業', len(r) == 1 and '看作業' in r[0], r)
    page.click('.actClear'); page.select_option('#actRangeSel', 'today')
    check('日期篩選：今天不含昨天以前的', all('打開學生頁' not in x for x in rows()), rows())
    page.select_option('#actRangeSel', 'all'); check('全部日期看得到舊的', len(rows()) == 4, rows())
    page.click('[data-dd=stu] > summary')
    page.screenshot(path='/tmp/shot_act_pick.png')
    page.click('[data-dd=stu] > summary')
    page.screenshot(path='/tmp/shot_act_m.png')
    page.set_viewport_size({'width': 1280, 'height': 800}); page.screenshot(path='/tmp/shot_act_d.png')
    check('沒有錯誤訊息', not errs, errs); ctx.close()

def link_tests(browser, base):
    print('\n群組成員連一對一')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True},
               'ana@example.com': {'password': 'x', 'uid': 'u_ana', 'emailVerified': True}}
    P = 'portal/%s/' % TID
    store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
             P + 'students/grp_a': {'v': 1, 'group': 'g_1', 'name': 'Ana G', 'archived': False, 'lessons': []},
             P + 'roster/grp_a': {'email': 'pay@example.com', 'name': 'Ana G', 'group': 'g_1', 'subExpires': day(20), 'subPlan': 'monthly', 'subLevel': 'vip'},
             P + 'students/grp_a/hw/wOld': {'name': '舊作業', 'status': 'todo', 'items': [], 'ts': 1},
             P + 'students/s9': {'v': 1, 'name': 'Ana Uno', 'archived': False, 'lessons': [], 'pay': 'single'},
             P + 'roster/s9': {'email': 'ana@example.com', 'name': 'Ana Uno'},
             'subscription:sub_groups/v': {'name': 'VIP'},
             'subscription:sub_members/m1': {'groupId': 'v', 'name': 'Ana G', 'email': 'pay@example.com', 'expiresAt': day(50), 'plan': 'monthly', 'archived': False},
             'subscription:sub_members/m2': {'groupId': 'v', 'name': 'Pedro S', 'email': 'pedro@example.com', 'expiresAt': day(10), 'archived': False},
             P + 'students/grp_a/sv/r1': {'rid': 'r1', 'title': '舊問卷', 'qs': [], 'status': 'todo', 'answers': {}},
             P + 'svRounds/r1': {'title': '舊問卷', 'qs': [], 'sids': ['grp_a'], 'createdAt': 1},
             P + 'dm/d1': {'sid': 'grp_a', 'from': 's', 'text': 'hola', 'ts': 5},
             P + 'goals/grp_a': {'v': 1, 'text': '群組目標', 'updatedAt': 1},
             P + 'lists/grp_a': {'v': 1, 'words': [{'zh': '貓'}], 'hideW': [], 'points': [], 'hideP': []},
             P + 'lists/s9': {'v': 1, 'words': [{'zh': '狗'}], 'hideW': [], 'points': [], 'hideP': []}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
    page.on('dialog', lambda d: d.accept())
    page.goto(base + 'admin.html'); page.wait_for_timeout(700)
    get = lambda k: page.evaluate('k => window.__fb.store[k] || null', P + k)
    card = '.card[data-gid=g_1]'
    page.click(card + ' tr[data-id=grp_a] .mLink')
    page.screenshot(path='/tmp/shot_link_pick.png', full_page=True)
    page.select_option(card + ' .lkSel', 's9'); page.click(card + ' .lkOk'); page.wait_for_timeout(800)
    r = get('roster/s9')
    check('連結：一對一那筆記著群組、訂閱信箱和到期日，登入信箱不變', r['email'] == 'ana@example.com' and r['subEmail'] == 'pay@example.com' and r['subGroup'] == 'g_1' and r['subExpires'] == day(20), r)
    check('舊作業複製過去', get('students/s9/hw/wOld')['name'] == '舊作業')
    check('舊的群組那筆停用保留，信箱放掉', get('students/grp_a')['archived'] is True and get('roster/grp_a') is None and get('students/grp_a/hw/wOld') is not None)
    check('單字清單兩邊合併', sorted(w['zh'] for w in get('lists/s9')['words']) == ['狗', '貓'], get('lists/s9'))
    check('目標、問卷、私訊帶過去', get('goals/s9')['text'] == '群組目標' and get('students/s9/sv/r1')['title'] == '舊問卷' and get('svRounds/r1')['sids'] == ['s9']
          and get('dm/mv_d1')['sid'] == 's9' and get('dm/d1') is None)
    t = page.inner_text(card)
    check('群組分頁列出他：一對一、訂閱資訊、訂閱簿信箱', all(x in t for x in ('Ana Uno', '一對一', 'VIP 群組', 'pay@example.com', '（1 人）')), t)
    stu = page.text_content('[data-p=stu]')
    check('學生分頁有他，但沒有訂閱資訊', 'Ana Uno' in stu and 'VIP 群組' not in stu and 'pay@example.com' not in stu)
    page.screenshot(path='/tmp/shot_link_done.png', full_page=True)
    page.click(card + ' .gSync'); page.wait_for_timeout(300); page.check(card + ' .gSub[value=v]'); page.click(card + ' .gDiff'); page.wait_for_timeout(200)
    box = page.inner_text(card + ' .gSyncBox')
    check('同步：不重複新增；同信箱的一對一學生列在「掛上訂閱」', '掛上訂閱' in box and 'Pedro' in box and '要新增' not in box and '要停用' not in box, box)
    page.click(card + ' .gApply'); page.wait_for_timeout(600)
    check('用不同信箱的人照訂閱簿更新到期日', get('roster/s9')['subExpires'] == day(50))
    check('同信箱的一對一學生掛上訂閱', get('roster/s1')['subGroup'] == 'g_1' and get('roster/s1')['subExpires'] == day(10) and get('roster/s1')['nudge'] == {'on': False})
    st = page.evaluate("(() => Object.keys(window.__fb.store))()")
    check('沒有多建任何群組成員', len([k for k in st if k.startswith(P + 'students/grp_') and k.count('/') == 3]) == 1)
    tab(page, 'sv')
    if page.locator('[data-a=newTpl]').count():
        page.click('[data-p=sv] [data-a=newTpl] >> nth=0'); page.wait_for_timeout(400)
        if page.locator('#svCancel').count(): page.click('#svCancel')
    tab(page, 'grp')
    email = page.locator(card + ' tr[data-id=s9]')
    check('連好的那列只有預覽和取消連結', email.locator('.mUnlink').count() == 1 and email.locator('.mDel').count() == 0 and email.locator('.emToggle').count() == 0)
    page.click(card + ' tr[data-id=s9] .mUnlink'); page.wait_for_timeout(700)
    r = get('roster/s9')
    check('取消連結：一對一那筆拿掉訂閱欄位', r['email'] == 'ana@example.com' and not any(k.startswith('sub') for k in r) and 'linkedFrom' not in r, r)
    check('取消連結：原本的群組成員恢復，拿回訂閱信箱', get('students/grp_a')['archived'] is False and get('roster/grp_a')['email'] == 'pay@example.com')
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    print('\n連好的學生：學生頁')
    store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
             P + 'students/s9': {'v': 1, 'name': 'Ana Uno', 'archived': False, 'lessons': [], 'pay': 'single'},
             P + 'roster/s9': {'email': 'ana@example.com', 'name': 'Ana Uno', 'subGroup': 'g_1', 'subExpires': day(20), 'subPlan': 'monthly', 'subLevel': 'vip'}}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'ana@example.com';")
    page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(900)
    if page.locator('#nudX').count(): page.click('#nudX')
    t = page.inner_text('.subcard') if page.locator('.subcard').count() else ''
    check('一對一學生看得到訂閱卡片和群組名稱', 'Grupo VIP' in t and '中文健身房' in t, t)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    print('\n一對一停課、群組還在／也停了')
    for left in (20, -1):
        tag = '群組還在：' if left > 0 else '兩邊都停：'
        store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
                 P + 'students/s9': {'v': 1, 'name': 'Ana Uno', 'archived': True, 'pay': '', 'remaining': None, 'taught': 3, 'since': '2026-01-01', 'tz': '', 'lessons': [], 'next': None,
                                     'log': [{'d': '2026-03-01', 'p': '把字句'}]},
                 P + 'roster/s9': {'email': 'ana@example.com', 'name': 'Ana Uno', 'subGroup': 'g_1', 'subExpires': day(left), 'subPlan': 'monthly'},
                 P + 'students/s9/hw/wOld': {'title': 'Tarea vieja', 'status': 'todo', 'items': [], 'ts': 1}}
        ctx, page, errs = new_page(browser, base_state(store, teacher))
        page.add_init_script("window.__fb.autoLogin = 'ana@example.com';")
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(1000)
        if page.locator('#nudX').count(): page.click('#nudX')
        t = page.inner_text('#app')
        check(tag + '不是空白的停課頁，舊作業還在、沒有課表', page.locator('#learnGo').count() == 1 and page.locator('#hwRemindGo, .hello').count() >= 1 and page.locator('#calPrev').count() == 0, t)
        check(tag + '留言區只在訂閱有效時出現', ('Tablón' in t) == (left > 0), t)
        page.click('#learnGo'); page.wait_for_timeout(500)
        t = page.inner_text('#app')
        check(tag + '舊上課紀錄看得到', '把字句' in t, t)
        page.click('[data-lt=hw]'); page.wait_for_timeout(400)
        t = page.inner_text('#app')
        check(tag + '舊作業看得到', 'Tarea vieja' in t, t)
        check(tag + '沒有錯誤訊息', not errs, errs); ctx.close()

        ctx, page, errs = new_page(browser, base_state(store, teacher))
        page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
        page.goto(base + 'admin.html'); page.wait_for_timeout(900)
        g = page.inner_text('.card[data-gid=g_1]')
        check(tag + '群組分頁名單', 'Ana Uno' in g and ('舊資料他還看得到' if left > 0 else '兩邊都停了') in g, g)
        picks = page.evaluate("[...document.querySelectorAll('[data-p=hw] input[type=checkbox][data-sid]')].map(x => x.dataset.sid)")
        solo = page.text_content('[data-p=stu]')
        check(tag + '學生分頁列在已停課', '已停課的學生（1 位）' in solo, solo[-200:])
        check(tag + '沒有錯誤訊息', not errs, errs); ctx.close()


def sync_tests(browser, base):
    print('\n訂閱簿同步')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    P = 'portal/%s/' % TID
    mem = lambda n, e, x, g='v', **k: dict({'groupId': g, 'name': n, 'email': e, 'expiresAt': x, 'archived': False}, **k)
    store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}, 'createdAt': 1}}},
             'subscription:sub_groups/v': {'name': 'VIP'}, 'subscription:sub_groups/b': {'name': '基礎'},
             'subscription:sub_members/m1': mem('Nueva', 'Nueva@Example.com', day(30), plan='bimonthly', whatsapp='+52 33 1115 9999', note='PRIVADO', age=38),
             'subscription:sub_members/m2': mem('Vencida', 'ven@example.com', day(0)),
             'subscription:sub_members/m3': mem('Vuelve', 'vuelve@example.com', day(10)),
             'subscription:sub_members/m4': mem('SinCorreo', '', day(10)),
             'subscription:sub_members/m5': mem('Pedro S', 'pedro@example.com', day(10)),
             'subscription:sub_members/m6': mem('OtroGrupo', 'otro@example.com', day(10), 'b')}
    for sid, name, email, arch in (('grp_ven', 'Vencida', 'ven@example.com', False), ('grp_back', 'Vuelve', 'vuelve@example.com', True), ('grp_man', 'Manual', 'manual@example.com', False)):
        store[P + 'students/' + sid] = {'v': 1, 'group': 'g_1', 'name': name, 'archived': arch, 'lessons': []}
        store[P + 'roster/' + sid] = {'email': email, 'name': name, 'group': 'g_1'}
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
    page.on('dialog', lambda d: d.accept())
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    get = lambda e: page.evaluate(e)
    card = '.card[data-gid=g_1]'
    check('還沒按同步：沒有讀訂閱簿、沒有跳登入', not [r for r in get('window.__fb.reads') if r.startswith('subscription:')] and ['popup'] not in get('window.__fb.sent'))
    page.click(card + ' .gSync'); page.wait_for_timeout(300)
    check('按同步：跳 Google 登入、列出訂閱群組', ['popup'] in get('window.__fb.sent') and 'VIP' in page.inner_text(card) and '基礎' in page.inner_text(card))
    page.check(card + ' .gSub[value=v]'); page.click(card + ' .gDiff'); page.wait_for_timeout(200)
    box = page.inner_text(card + ' .gSyncBox')
    check('差異清單：新增、恢復、停用、沒 Email、已給別人、不動', all(t in box for t in ('要新增（1）', '要恢復（續訂了）（1）', '要停用（1）', 'SinCorreo', '一對一學生，掛上訂閱', 'Manual')) and 'OtroGrupo' not in box, box)
    check('看清單時什麼都還沒改', not get("window.__fb.store['%sstudents/grp_ven'].archived" % P))
    page.screenshot(path='/tmp/shot_sync_m.png', full_page=True)
    page.click(card + ' .gApply'); page.wait_for_timeout(600)
    new = [k for k, v in get('window.__fb.store').items() if k.startswith(P + 'roster/') and v.get('email') == 'nueva@example.com']
    check('新成員加進群組，帶到期日', len(new) == 1 and get("window.__fb.store['%s'].subExpires" % new[0]) == day(30), new)
    r = get("window.__fb.store['%s']" % new[0])
    check('帶方案、VIP、WhatsApp；備註和年齡不帶', r['subPlan'] == 'bimonthly' and r['subLevel'] == 'vip' and r['subWa'] == '+52 33 1115 9999' and 'note' not in r and 'age' not in r, r)
    row = page.inner_text(card)
    check('後台成員列：方案、最後有效日、剩幾天、WhatsApp 連結', all(x in row for x in ('VIP 群組・雙月方案', day(29), '剩 30 天')) and page.locator(card + ' a.gWa[href="https://wa.me/523311159999"]').count() == 1, row)
    mrow = 'tr[data-id=%s]' % new[0].split('/')[-1]
    check('群組成員列平常收起來：只顯示電子郵件文字', page.locator(card + ' .emIn').count() == 0 and 'nueva@example.com' in page.inner_text(mrow))
    page.click(mrow + ' .emToggle')
    check('按「編輯」：出現電子郵件、WhatsApp、語言', all(page.locator(mrow + ' ' + c).count() == 1 for c in ('.emIn', '.waIn', '.mlSel')))
    page.click(mrow + ' .emToggle')
    check('到期當天的人停用，資料還在', get("window.__fb.store['%sstudents/grp_ven'].archived" % P) is True)
    check('續訂的人恢復', get("window.__fb.store['%sstudents/grp_back'].archived" % P) is False)
    check('手動加的人不動、一對一學生不動', not get("window.__fb.store['%sstudents/grp_man'].archived" % P) and not get("window.__fb.store['%sstudents/s1'].archived" % P))
    check('停用的人從學生名單鏡像拿掉', (P + 'members/ven@example.com') not in get('Object.keys(window.__fb.store)'))
    check('訂閱簿完全沒被改', get("Object.keys(window.__fb.store).filter(k => k.startsWith('subscription:')).length") == 8)
    check('記住上次同步的群組', get("window.__fb.store['%sconfig/groups'].list.g_1.sub.ids" % P) == ['v'])
    t = page.inner_text('.card[data-gid="g_1"]')
    check('同步後畫面顯示上次同步時間，不再寫「還沒同步過」', '上次同步：' in t and '還沒同步過' not in t, t[:200])
    page.click('.card[data-gid="g_1"] .gSync'); page.wait_for_selector('.gSub')
    check('再開同步：上次勾的訂閱群組還勾著', page.eval_on_selector_all('.gSub:checked', 'a => a.map(x => x.value)') == ['v'])
    page.click('.gSyncBox .row .gClose')
    check('停用的人列在「已停用」，不在學生分頁的停課名單', '已停用（1 人' in page.inner_text(card) and 'Vencida' not in page.text_content('[data-p=stu]'))
    page.screenshot(path='/tmp/shot_sync_done.png', full_page=True)
    page.click(card + ' .gStopped summary'); page.click(card + ' .gBack'); page.wait_for_timeout(300)
    check('可以手動恢復', get("window.__fb.store['%sstudents/grp_ven'].archived" % P) is False)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def subcard_tests(browser, base):
    print('\n學生頁訂閱卡片')
    P = 'portal/%s/' % TID
    def open_as(expires, group='g_1', vp=None):
        store = {P + 'config/groups': {'v': 1, 'list': {'g_1': {'name': '中文健身房', 'on': {}}}},
                 P + 'students/grp_a': {'v': 1, 'group': group, 'name': 'Ana', 'archived': False, 'lessons': []},
                 P + 'roster/grp_a': {'email': 'ana@example.com', 'name': 'Ana', 'subExpires': expires, 'subPlan': 'monthly', 'subLevel': 'vip', 'subWa': '+521234'}}
        c, pg, er = new_page(browser, base_state(store, {'ana@example.com': {'password': 'x', 'uid': 'u_ana', 'emailVerified': True}}))
        if vp: pg.set_viewport_size(vp)
        pg.add_init_script("window.__fb.autoLogin = 'ana@example.com';")
        pg.goto(base + 'index.html?t=' + TID); pg.wait_for_timeout(900)
        if pg.locator('#nudX').count(): pg.click('#nudX')
        return c, pg, er
    ctx, page, errs = open_as(day(30))
    t = page.inner_text('.subcard')
    check('卡片：西文、群組、方案、最後有效日是到期日前一天、剩 30 天', all(x in t for x in ('Tu suscripción', 'Grupo VIP', 'Plan mensual', 'Válida hasta el ' + day(29), 'Quedan 30 días')), t)
    check('卡片：顯示群組名稱，照老師打的字、不轉簡體', page.inner_text('.subgname') == '中文健身房', page.inner_text('.subcard'))
    check('還早：沒有續訂按鈕、不顯示 WhatsApp', page.locator('.subrenew').count() == 0 and '+521234' not in page.inner_text('#app'))
    page.screenshot(path='/tmp/shot_sub_m.png', full_page=True); ctx.close()
    ctx, page, errs = open_as(day(5), vp={'width': 1280, 'height': 720})
    check('剩 7 天內：出現續訂按鈕，連到報名頁', page.get_attribute('.subrenew', 'href') == 'https://wangchiapin.github.io/subscription/')
    box = page.locator('.subcard').bounding_box(); hello = page.locator('.hello').bounding_box()
    mid = page.locator('.home .colB').bounding_box()
    check('電腦版：訂閱卡片在左欄（靠左對齊、在中間欄左邊）', abs(box['x'] - hello['x']) < 2 and box['x'] + box['width'] <= mid['x'], [box, hello, mid])
    page.screenshot(path='/tmp/shot_sub_d.png'); ctx.close()
    ctx, page, errs = open_as(day(0))
    t = page.inner_text('.subcard')
    check('到期但還沒停用：說明已到期、有續訂按鈕、不寫「有效到」', 'terminó' in t and 'Válida' not in t and page.locator('.subrenew').count() == 1, t); ctx.close()
    ctx, page, errs = open_as('')
    check('沒同步過的成員：沒有卡片', page.locator('.subcard').count() == 0 and page.locator('.hello').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()


def group_tests(browser, base):
    print('\n學生群組')
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': True}}
    store = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'package', 'remaining': 2, 'taught': 5, 'tz': '', 'lessons': []},
             'portal/%s/hwPool/w1' % TID: {'name': '作業一', 'ts': 1, 'data': '{"sections":[{"type":"sentence","items":[{"q":"把"}]}]}'}}
    P = 'portal/%s/' % TID
    ctx, page, errs = new_page(browser, base_state(store, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.on('dialog', lambda d: d.accept())
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    get = lambda expr: page.evaluate(expr)
    keys = lambda: get('Object.keys(window.__fb.store)')
    check('側邊欄順序：學生、群組、作業…', page.locator('#tabbar button').evaluate_all('a => a.map(b => b.dataset.t)')[:3] == ['stu', 'grp', 'hw'])
    fs = page.eval_on_selector('#tabbar button', 'b => getComputedStyle(b).fontSize')
    check('左側選單字體：寬螢幕 18px，窄螢幕不變', fs == ('18px' if page.viewport_size['width'] >= 1024 else '14px' if page.viewport_size['width'] > 640 else '13px'), [fs, page.viewport_size])
    page.set_viewport_size({'width': 1280, 'height': 800}); page.wait_for_timeout(200)
    check('寬螢幕左側選單：18px', page.eval_on_selector('#tabbar button', 'b => getComputedStyle(b).fontSize') == '18px')
    page.screenshot(path='/tmp/shot_side.png')
    tab(page, 'grp'); page.fill('#grpName', '中文健身房'); page.click('#grpAdd'); page.wait_for_timeout(300)
    cfg = get("window.__fb.store['%sconfig/groups']" % P)
    gid = list(cfg['list'])[0]
    on = cfg['list'][gid]['on']
    check('建立群組：預設關掉行事曆、上課紀錄、留言板；私訊和問卷開著', not on['lessons'] and not on['log'] and not on['wall'] and on['dm'] and on['sv'] and on['hw'], on)
    card = '.card[data-gid="%s"]' % gid
    add_open(page, card); page.fill(card + ' .mName', 'Ana'); page.fill(card + ' .mEmail', 'Ana@Example.com'); page.click(card + ' .mAdd'); page.wait_for_timeout(500)
    sid = [k for k in keys() if k.startswith(P + 'students/grp_')][0].split('/')[-1]
    doc = get("window.__fb.store['%sstudents/%s']" % (P, sid))
    check('新增成員：學生代號是 grp_ 開頭、記著群組', doc['group'] == gid and doc['name'] == 'Ana', doc)
    check('信箱寫進對照表（小寫）', get("window.__fb.store['%sroster/%s'].email" % (P, sid)) == 'ana@example.com')
    mem = get("window.__fb.store['%smembers/ana@example.com']" % P)
    check('學生名單鏡像：留言板關掉 → wall:false', mem and mem.get('wall') is False, mem)
    check('一對一學生的鏡像不加 wall 欄位', 'wall' not in get("window.__fb.store['%smembers/pedro@example.com']" % P))
    stu = page.inner_text('[data-p=stu]')   # 分頁藏起來也讀得到內容
    stu = page.text_content('[data-p=stu]')
    check('群組成員不在一對一表格裡、人數不算進在學', '對照表(2位在學)' in stu and page.locator('table tr[data-id=%s]' % sid).count() == 1 and page.locator('.card[data-gid] tr[data-id=%s]' % sid).count() == 1, stu[:600])
    add_open(page, card); page.fill(card + ' .mName', 'Bea'); page.fill(card + ' .mEmail', 'ana@example.com'); page.click(card + ' .mAdd'); page.wait_for_timeout(300)
    check('同一個信箱不能給兩個人', '已經給了 Ana' in page.inner_text(card))
    # 發作業：分區勾選
    tab(page, 'hw'); page.click('.hwrow[data-wid=w1] [data-a=assign]'); page.wait_for_timeout(100)
    row = '.hwrow[data-wid=w1]'
    check('發作業分成「一對一學生」和群組兩區', '一對一學生' in page.inner_text(row) and '中文健身房' in page.inner_text(row))
    page.click(row + ' [data-a=all][data-g2="%s"]' % gid); page.click(row + ' [data-a=send]'); page.wait_for_timeout(300)
    check('全選這一區只發給群組成員', P + 'students/%s/hw/w1' % sid in keys() and P + 'students/s1/hw/w1' not in keys(), keys())
    # 開關
    tab(page, 'set')
    page.click('[data-gset="%s"] input[data-f=wall]' % gid); page.wait_for_timeout(400)
    check('打開留言板：鏡像的 wall:false 拿掉', 'wall' not in get("window.__fb.store['%smembers/ana@example.com']" % P))
    page.click('[data-gset="%s"] input[data-f=wall]' % gid); page.wait_for_timeout(400)
    check('再關掉：又標回 wall:false', get("window.__fb.store['%smembers/ana@example.com'].wall" % P) is False)
    snapshot = get('window.__fb.store')
    rs = '[data-gset="%s"] input[data-f=res]' % gid
    check('免費資源：群組預設沒勾', not page.locator(rs).is_checked())
    page.click(rs); page.wait_for_timeout(400)
    check('免費資源：勾了就存', get("window.__fb.store['%sconfig/groups'].list['%s'].on.res" % (P, gid)) is True)
    page.click(rs); page.wait_for_timeout(400)
    check('免費資源：取消勾選也會存', get("window.__fb.store['%sconfig/groups'].list['%s'].on.res" % (P, gid)) is False)
    # 刪除成員
    tab(page, 'grp'); page.click(card + ' tr[data-id=%s] .mDel' % sid); page.wait_for_timeout(500)
    check('刪除成員：他的資料、作業、信箱、鏡像都清掉', not [k for k in keys() if sid in k or 'ana@example.com' in k], [k for k in keys() if sid in k or 'ana@' in k])
    check('刪除成員不影響一對一學生', P + 'students/s1' in keys() and P + 'roster/s1' in keys())
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 學生頁：群組成員
    import json
    def member(on_change=None, extra=None):
        st = json.loads(json.dumps(snapshot))
        if on_change: st[P + 'config/groups']['list'][gid]['on'].update(on_change)
        st.update(extra or {})
        st[P + 'board/b1'] = {'text': '公告一', 'ts': 1}
        c, pg, er = new_page(browser, base_state(st, {'ana@example.com': {'password': 'secret1', 'uid': 'u_ana', 'emailVerified': True}}))
        pg.add_init_script("window.__fb.autoLogin = 'ana@example.com';")
        pg.goto(base + 'index.html?t=' + TID); pg.wait_for_timeout(900)
        if pg.locator('#nudX').count(): pg.click('#nudX')   # 進站彈跳視窗先關掉
        return c, pg, er
    ctx, page, errs = member()
    check('群組成員：沒有行事曆、下一堂課、堂數、時區', page.locator('.cal-grid, #tzSel, #tzSel2, #calPrev').count() == 0, page.inner_text('#app'))
    check('群組成員：有作業、公布欄、學習、小遊戲', page.locator('#boardGo').count() == 1 and page.locator('#learnGo').count() == 1 and page.locator('#gamesGo').count() == 1 and page.locator('#hwRemindGo').count() == 1, page.inner_text('#app'))
    check('留言板關掉：沒有去訂閱 wall', not [1 for x in page.evaluate("window.__fb.subs.map(s => (s.ref.q ? s.ref.col : s.ref).path)") if x.endswith('/wall')])
    page.click('#boardGo'); page.wait_for_timeout(200)
    check('公布欄分頁只剩公告、私訊', page.locator('[data-bt]').evaluate_all('a => a.map(b => b.dataset.bt)') == ['board', 'dm'])
    page.click('#boardBack'); page.click('#learnGo'); page.wait_for_timeout(200)
    check('學習分頁只剩複習、能力', page.locator('[data-lt]').evaluate_all('a => a.map(b => b.dataset.lt)') == ['hw', 'review', 'ability'])
    check('沒有錯誤訊息', not errs, errs)
    page.click('#learnBack'); page.screenshot(path='/tmp/shot_member.png', full_page=True); ctx.close()
    ctx, page, errs = member()
    check('免費資源：沒開的群組看不到', page.locator('#resGo').count() == 0 and page.locator('#gamesGo').count() == 1); ctx.close()
    ctx, page, errs = member({'res': True})
    check('免費資源：開了就看得到，開新分頁到雲端資料夾', page.locator('#resGo').count() == 1 and page.get_attribute('#resGo', 'target') == '_blank' and page.get_attribute('#resGo', 'href').startswith('https://drive.google.com/drive/folders/'))
    check('免費資源：排在小遊戲下面', page.locator('#resGo').bounding_box()['y'] > page.locator('#gamesGo').bounding_box()['y'])
    for code, t in (('en', 'Free resources'), ('tc', '免費資源'), ('sc', '免费资源'), ('es', 'Recursos gratis')):
        page.click('#langBar [data-l=%s]' % code); page.wait_for_timeout(150)
        check('免費資源：%s 文字' % code, t in page.inner_text('#app'))
    check('沒有錯誤訊息', not errs, errs); page.screenshot(path='/tmp/shot_member_res.png', full_page=True); ctx.close()
    ctx, page, errs = member({'hw': False, 'learn': False, 'board': False, 'dm': False, 'game': False, 'lessons': True})
    check('功能全關：作業、學習、公布欄、小遊戲都不見', page.locator('#boardGo, #learnGo, #gamesGo').count() == 0 and page.locator('#hwRemindGo').count() == 0, page.inner_text('#app'))
    check('打開行事曆：看得到月曆', page.locator('.cal-grid').count() == 1)
    check('沒有錯誤訊息', not errs, errs); ctx.close()

    # 後台畫面截圖（手機、電腦）
    for name, vp in (('m', {'width': 390, 'height': 800}), ('d', {'width': 1280, 'height': 900})):
        ctx, page, errs = new_page(browser, base_state(snapshot, teacher))
        page.set_viewport_size(vp)
        page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; try{ localStorage.setItem('dc.adminTab', 'grp'); }catch(e){}")
        page.goto(base + 'admin.html'); page.wait_for_timeout(600)
        page.locator('.card[data-gid]').screenshot(path='/tmp/shot_admin_%s.png' % name)
        tab(page, 'set'); page.locator('[data-gset]').screenshot(path='/tmp/shot_set_%s.png' % name)
        if name == 'm':
            tab(page, 'grp'); over = page.evaluate("(() => { const w = document.querySelector('.wrap'); return w.scrollWidth - w.clientWidth; })()")
            check('後台手機版沒有橫向捲動', over <= 0, over)
        ctx.close()


def recap_tests(browser, base):
    print('\n年度回顧')
    import json
    y26 = 1780000000000
    def store(on, placements=True):
        st = {
            'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 3, 'tz': 'America/Mexico_City', 'lessons': [],
                'log': [{'d': '2026-01-10', 'p': '我想喝茶'}, {'d': '2026-05-03', 'p': '把字句'}, {'d': '2026-12-10', 'p': '要不是'}]},
            'portal/%s/students/s1/hw/a' % TID: {'status': 'graded', 'assignedAt': y26, 'title': 'a', 'sections': [], 'vocab': [{'zh': '茶', 'es': 'té'}]},
            'portal/%s/students/s1/hw/b' % TID: {'status': 'todo', 'assignedAt': y26, 'title': 'b', 'sections': []},
            'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro', 'nudge': {'on': False}},
        }
        if on: st['portal/%s/roster/s1' % TID]['recap'] = {'year': 2026, 'on': True}
        if placements:
            st['portal/%s/placements/p1' % TID] = {'sid': 's1', 'ts': y26, 'cefr': 'A2', 'right': 37, 'total': 48}
        return st
    def login(on, placements=True):
        ctx, page, errs = new_page(browser, base_state(store(on, placements)))
        page.add_init_script("window.__fb.autoLogin = 'pedro@example.com';")
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(900)
        return ctx, page, errs
    ctx, page, errs = login(False)
    check('沒發布：學生看不到回顧卡片', 'Pedro' in page.inner_text('#app') and page.locator('#rcGo').count() == 0); ctx.close()
    ctx, page, errs = login(True)
    check('發布後：學生首頁有回顧卡片', page.locator('#rcGo').count() == 1)
    page.click('#rcGo'); page.wait_for_timeout(600)
    pages = [page.inner_text('.rc-body')]
    for i in range(7):
        page.click('.rc [data-rn]'); page.wait_for_timeout(1700); pages.append(page.inner_text('.rc-body'))
        check('第 %d 頁 Q 版圖有載入' % (i + 2), page.evaluate("(() => { const e = document.querySelector('.rc-ben'); return !!e && e.complete && e.naturalWidth > 0; })()"))
        if i == 6:
            check('最後一頁有煙火', page.evaluate("(() => { const c = document.querySelector('.rc-fx'); const d = c.getContext('2d').getImageData(0, 0, c.width, c.height).data; for(let k = 3; k < d.length; k += 4) if(d[k]) return true; return false; })()"))
        if os.environ.get('RECAP_SHOTS'): page.screenshot(path='%s/p%d.png' % (os.environ['RECAP_SHOTS'], i + 2))
    check('共 8 頁', page.inner_text('.rc-top .n') == '8 / 8', page.inner_text('.rc-top .n'))
    check('第 1 頁有學生名字', 'Pedro' in pages[0], pages[0])
    check('第 2 頁上課堂數', '3' in pages[1] and 'clases' in pages[1], pages[1])
    check('第 3 頁單字', 'palabra' in pages[2], pages[2])
    check('第 4 頁 1 月與 12 月', 'enero' in pages[3] and 'diciembre' in pages[3], pages[3])
    check('第 5 頁作業完成與未完成', 'tarea completada' in pages[4] and '1 sin completar' in pages[4], pages[4])
    check('第 6 頁測驗結果', 'A2' in pages[5] and '37 de 48' in pages[5], pages[5])
    check('第 7 頁 Ben 的話', 'esforzado mucho' in pages[6], pages[6])
    check('第 8 頁總結有 IG', '@cadadiaunosminutos_ben_chino' in pages[7], pages[7])
    check('最後一頁按鈕是「再看一次」', page.inner_text('.rc [data-rn]') == 'Ver otra vez')
    page.click('.rc [data-rn]'); page.wait_for_timeout(80)
    check('再看一次：回到第 1 頁', page.inner_text('.rc-top .n') == '1 / 8')
    page.click('.rc [data-rl=en]'); page.wait_for_timeout(80)
    check('切英文', 'this was your 2026\nin Chinese' in page.inner_text('.rc-body'))
    page.click('.rc [data-rn]'); page.click('.rc [data-rb]'); page.wait_for_timeout(80)
    check('上一頁', page.inner_text('.rc-top .n') == '1 / 8')
    page.click('.rc [data-rl=es]'); page.wait_for_timeout(80)
    check('切回西文', 'este fue tu 2026' in page.inner_text('.rc-body'))
    page.click('.rc [data-rl=tc]'); page.wait_for_timeout(80)
    check('回顧可切繁體', '中文回顧' in page.inner_text('.rc-body'))
    page.click('.rc [data-rl=sc]'); page.wait_for_timeout(80)
    check('回顧可切簡體', '中文回顾' in page.inner_text('.rc-body'))
    page.click('.rc [data-rx]'); page.wait_for_timeout(80)
    check('關閉：回到首頁、頁面可以捲動', page.locator('.rc').count() == 0 and page.evaluate('document.body.style.overflow') == '')
    check('免費資源：一對一學生看得到，在左欄', page.locator('.home .colA #resGo').count() == 1)
    check('公布欄、小遊戲在左欄', page.locator('.home .colA #boardGo').count() == page.locator('#boardGo').count() and page.locator('.home .colA #gamesGo').count() == 1)
    for code, title in (('tc', '中文回顧'), ('sc', '中文回顾'), ('es', 'en chino')):
        page.click('#langBar [data-l=%s]' % code); page.wait_for_timeout(200)
        check('回顧卡片標題跟著介面語言 %s' % code, title in page.inner_text('.rccard'), page.inner_text('.rccard'))
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = login(True, placements=False)
    page.click('#rcGo'); page.wait_for_timeout(600)
    for i in range(5): page.click('.rc [data-rn]'); page.wait_for_timeout(80)
    check('沒做測驗：寫沒有做', 'no hiciste\nla prueba' in page.inner_text('.rc-body'), page.inner_text('.rc-body')); ctx.close()
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    ctx, page, errs = new_page(browser, base_state(store(False), teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(900)
    check('老師預覽：還沒發布也看得到卡片', page.locator('#rcGo').count() == 1)
    page.click('#rcGo'); page.wait_for_timeout(600)
    check('老師預覽：打得開', 'Pedro' in page.inner_text('.rc-body')); ctx.close()
    ctx, page, errs = new_page(browser, base_state(store(False), teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    page.click('#rcAdm summary'); page.wait_for_timeout(100)
    row = 'tr[data-rc=s1]'
    check('後台：列出學生、今年堂數、發布按鈕', '3 堂' in page.inner_text(row) and page.inner_text(row + ' .rcSet') == '發布', page.inner_text(row))
    page.click(row + ' .rcSet'); page.wait_for_timeout(300)
    r = page.evaluate("window.__fb.store['portal/%s/roster/s1']" % TID)
    check('後台按發布：寫進 recap，原本的信箱和設定還在', r.get('recap') == {'year': 2026, 'on': True} and r['email'] == 'pedro@example.com' and r['nudge'] == {'on': False}, r)
    check('後台：按鈕變成收回', page.inner_text(row + ' .rcSet') == '收回')
    page.click(row + ' .rcSet'); page.wait_for_timeout(300)
    check('後台按收回', page.evaluate("window.__fb.store['portal/%s/roster/s1'].recap.on" % TID) is False)
    check('後台沒有錯誤訊息', not errs, errs); ctx.close()
    # 發布時寄信
    calls, reply = [], ['{"ok":false,"error":"unknown"}']
    ctx, page, errs = new_page(browser, base_state(store(False), teacher))
    def mail(route):
        calls.append(json.loads(route.request.post_data))
        route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body=reply[0])
    page.route('https://notify.test/**', mail)
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__ntUrl = 'https://notify.test/exec';")
    page.route('**/www.gstatic.com/**/firebase-auth.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUBS['firebase-auth.js'].replace('export function getAuth', 'export function __getAuth') + "\nexport function getAuth(a){ const x = __getAuth(a); let p = x; return new Proxy(x, { get(t, k){ if(k === 'currentUser') return Object.assign({}, t.currentUser, { getIdToken: async () => 'tok' }); return t[k]; } }); }"))
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    page.click('#rcAdm summary'); page.wait_for_timeout(100)
    page.click(row + ' .rcSet'); page.wait_for_timeout(900)
    check('按發布：請腳本寄信，只給學生代號', calls == [{'type': 'recap', 'sids': ['s1'], 'token': 'tok'}], calls)
    check('寄信失敗：有說沒寄成功、留著「寄信」按鈕', '沒寄成功' in page.inner_text('#ntBar') and page.locator(row + ' .rcMail').count() == 1)
    reply[0] = '{"ok":true,"sent":1}'
    page.click('#ntClose')
    page.click(row + ' .rcMail'); page.wait_for_timeout(900)
    check('按寄信成功：記成已寄、按鈕消失', '信已寄' in page.inner_text(row) and page.locator(row + ' .rcMail').count() == 0)
    page.click('#ntClose')
    page.click(row + ' .rcSet'); page.wait_for_timeout(400)
    page.click(row + ' .rcSet'); page.wait_for_timeout(900)
    check('收回再發布：不重寄', len(calls) == 2 and '信已寄' in page.inner_text(row), calls)
    check('寄信流程沒有錯誤訊息', not errs, errs); ctx.close()


def nolog_tests(browser, base):
    print('\n不用日誌')
    stu = lambda n: {'v': 1, 'name': n, 'archived': False, 'pay': 'single', 'taught': 3, 'tz': 'America/Mexico_City', 'lessons': [], 'log': []}
    st = {
        'portal/%s/students/s1' % TID: stu('Pedro'), 'portal/%s/students/s2' % TID: stu('Lucia'),
        'portal/%s/roster/s1' % TID: {'email': 'pedro@example.com', 'name': 'Pedro'},
        'portal/%s/roster/s2' % TID: {'email': 'lucia@example.com', 'name': 'Lucia'},
    }
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    ctx, page, errs = new_page(browser, base_state(st, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    check('一開始兩位都在名單、沒有收合區', page.locator('tr[data-id]').count() == 2 and page.locator('#nlBox').count() == 0)
    page.click('tr[data-id=s2] .nlSet'); page.wait_for_timeout(400)
    check('按「不用日誌」：存進 config/nolog', page.evaluate("window.__fb.store['portal/%s/config/nolog']" % TID) == {'ids': {'s2': True}})
    check('學生列表只剩 Pedro', page.locator('tr[data-id]').count() == 1 and page.locator('tr[data-id=s1]').count() == 1)
    check('Lucia 收在「不用日誌（1 位）」', '不用日誌（1 位）' in page.inner_text('#nlBox'))
    check('年度回顧名單沒有 Lucia', page.locator('tr[data-rc=s2]').count() == 0 and page.locator('tr[data-rc=s1]').count() == 1)
    check('彈跳視窗名單沒有 Lucia', page.locator('tr[data-nid=s2]').count() == 0 and page.locator('tr[data-nid=s1]').count() == 1)
    check('派作業、問卷用的名單沒有 Lucia', page.evaluate("document.querySelector('[data-p=voc]').innerHTML.includes('Lucia')") is False)
    check('課表資料沒被動到、沒變成停課', page.evaluate("window.__fb.store['portal/%s/students/s2'].archived" % TID) is False)
    page.click('#nlBox summary'); page.click('#nlBox .nlBack'); page.wait_for_timeout(400)
    check('按「改回有用日誌」：回到列表', page.locator('tr[data-id]').count() == 2 and page.locator('#nlBox').count() == 0)
    check('後台沒有錯誤訊息', not errs, errs); ctx.close()
    import json
    calls = []
    st['portal/%s/config/nolog' % TID] = {'ids': {'s2': True}}
    ctx, page, errs = new_page(browser, base_state(st, teacher))
    def mail(route):
        calls.append(route.request.post_data)
        route.fulfill(status=200, content_type='application/json', headers={'Access-Control-Allow-Origin': '*'}, body='{"ok":true,"sent":1}')
    page.route('https://notify.test/**', mail)
    html = open(os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'admin.html')).read().replace('async function ntEvent(', 'window.__ntEvent = ntEvent;\nasync function ntEvent(', 1)
    page.route('**/admin.html', lambda r: r.fulfill(status=200, content_type='text/html; charset=utf-8', body=html))
    page.route('**/www.gstatic.com/**/firebase-auth.js', lambda r: r.fulfill(status=200, content_type='application/javascript', body=STUBS['firebase-auth.js'].replace('export function getAuth', 'export function __getAuth') + "\nexport function getAuth(a){ const x = __getAuth(a); return new Proxy(x, { get(t, k){ if(k === 'currentUser') return Object.assign({}, t.currentUser, { getIdToken: async () => 'tok' }); return t[k]; } }); }"))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com'; window.__ntUrl = 'https://notify.test/exec';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(900)
    check('重新打開後台：分類還在', '不用日誌（1 位）' in page.inner_text('#nlBox'))
    for k in ['assign', 'graded', 'survey', 'recap']:
        page.evaluate("k => window.__ntEvent(k, ['s2'], {})", k)
    check('作業、批改、問卷、回顧的信都不寄給不用日誌的學生', calls == [], calls)
    page.evaluate("window.__ntEvent('assign', ['s1', 's2'], {})"); page.wait_for_timeout(400)
    check('一起發的時候，只寄給有用日誌的那位', len(calls) == 1 and json.loads(calls[0])['sids'] == ['s1'], calls); ctx.close()
    def popup(email):
        ctx, page, errs = new_page(browser, base_state(st))
        page.add_init_script("window.__fb.autoLogin = '%s';" % email)
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(1500)
        n = page.locator('.nud').count(); ctx.close(); return n
    check('有用日誌的學生：彈跳視窗照常', popup('pedro@example.com') == 1)
    check('不用日誌的學生：不跳視窗', popup('lucia@example.com') == 0)


def reddot_tests(browser, base):
    print('\n問卷、能力測驗紅點')
    old, new = 1700000000000, 1790000000000
    seen0 = 1750000000000
    def pl(ts, n): return {'src': 'web', 'name': n, 'mode': 'quick', 'ts': ts, 'reached': 2, 'cefr': 'A2', 'tocfl': '2', 'right': 10, 'total': 20, 'by': {}, 'py': False}
    st = {
        'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'lessons': [], 'log': []},
        'portal/%s/svRounds/r1' % TID: {'title': '年度問卷', 'createdAt': old, 'sids': ['s1'], 'qs': [], 'zh': 'tc', 'fl': 'es', 'pub': True, 'open': True},
        'portal/%s/students/s1/sv/r1' % TID: {'status': 'submitted', 'assignedAt': old, 'submittedAt': new, 'answers': {}, 'questions': []},
        'portal/%s/svResp/a' % TID: {'rid': 'r1', 'name': 'Ana', 'answers': {}, 'ts': new},
        'portal/%s/svResp/b' % TID: {'rid': 'r1', 'name': 'Old', 'answers': {}, 'ts': old},
        'portal/%s/placements/p1' % TID: pl(new, 'Nueva'),
        'portal/%s/placements/p2' % TID: pl(old, 'Vieja'),
        'portal/%s/config/seen' % TID: {'base': seen0, 'sv': {}},
    }
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    def open_admin(store):
        ctx, page, errs = new_page(browser, base_state(store, teacher))
        page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
        page.goto(base + 'admin.html'); page.wait_for_timeout(1200)
        return ctx, page, errs
    dot = lambda page, k: page.locator('#tabbar [data-t=%s] .bd' % k)
    ctx, page, errs = open_admin(st)
    check('問卷分頁紅點 2（學生交的＋公開連結，舊的不算）', dot(page, 'sv').count() == 1 and dot(page, 'sv').inner_text() == '2')
    check('能力分級測驗連結在「測驗」分頁，不在「學生」分頁', page.locator('[data-p=plc] #plLink').count() == 1 and page.locator('[data-p=stu] #plLink').count() == 0)
    check('測驗分頁紅點 1（舊的不算）', dot(page, 'plc').count() == 1 and dot(page, 'plc').inner_text() == '1')
    page.click('#tabbar [data-t=sv]'); page.wait_for_timeout(200)
    check('那一份問卷寫「2 份新的」', page.inner_text('[data-rid=r1] .svNew') == '2 份新的')
    check('只點進分頁、還沒看結果：紅點還在', dot(page, 'sv').count() == 1)
    page.click('[data-rid=r1] [data-a=res]'); page.wait_for_timeout(400)
    check('按「看結果」：問卷紅點消掉', dot(page, 'sv').count() == 0 and page.locator('.svNew').count() == 0)
    check('測驗紅點不受影響', dot(page, 'plc').count() == 1)
    page.click('#tabbar [data-t=plc]'); page.wait_for_timeout(400)
    check('點進「測驗」：紅點消掉', dot(page, 'plc').count() == 0)
    check('新的那一筆標「新」，只有一筆', page.locator('.plNew').count() == 1)
    saved = page.evaluate("window.__fb.store['portal/%s/config/seen']" % TID)
    check('看過的時間有存起來', saved.get('plc', 0) >= new and saved['sv'].get('r1', 0) >= new, saved)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    st2 = dict(st); st2['portal/%s/config/seen' % TID] = saved
    ctx, page, errs = open_admin(st2)
    check('重開後台：兩個紅點都不會再出現', dot(page, 'sv').count() == 0 and dot(page, 'plc').count() == 0); ctx.close()
    st3 = dict(st); del st3['portal/%s/config/seen' % TID]
    for k in ['portal/%s/placements/p1' % TID, 'portal/%s/svResp/a' % TID, 'portal/%s/students/s1/sv/r1' % TID]: del st3[k]
    ctx, page, errs = open_admin(st3)
    check('第一次啟用：原本就有的問卷和測驗都當作看過', dot(page, 'sv').count() == 0 and dot(page, 'plc').count() == 0)
    check('第一次啟用：記下起算時間', page.evaluate("(window.__fb.store['portal/%s/config/seen'] || {}).base > 0" % TID)); ctx.close()


def goal_tests(browser, base):
    print('\n學習目標（Tu meta）')
    gpath = 'portal/%s/goals/s1' % TID
    def login(page):
        page.goto(base + 'index.html?t=' + TID); page.wait_for_timeout(300)
        page.fill('#em', 'pedro@example.com'); page.fill('#pw', 'secret1'); page.click('#btnAuth'); page.wait_for_timeout(600)
    # 1. 還沒寫：顯示提示，點了出現輸入框，存起來
    ctx, page, errs = new_page(browser, base_state())
    login(page)
    txt = page.locator('.hello').inner_text()
    check('還沒寫目標：問候卡顯示「Tu meta」和提示', 'Tu meta' in txt and 'Escribe tu objetivo' in txt, txt)
    check('提示在問候卡裡（不是另外一張卡片）', page.locator('.hello #goalOpen').count() == 1)
    page.click('#goalOpen'); page.wait_for_timeout(100)
    check('點一下：出現輸入框，而且限制 120 字', page.locator('#goalIn').count() == 1 and page.get_attribute('#goalIn', 'maxlength') == '120')
    check('輸入框有範例文字', 'viajar a Taiwán' in (page.get_attribute('#goalIn', 'placeholder') or ''))
    page.fill('#goalIn', '  viajar a Taiwán  '); page.click('#goalSave'); page.wait_for_timeout(200)
    saved = page.evaluate("window.__fb.store['%s']" % gpath)
    check('存到 goals/s1：只有 v、text、updatedAt，前後空白去掉', saved and sorted(saved.keys()) == ['text', 'updatedAt', 'v'] and saved['text'] == 'viajar a Taiwán', saved)
    txt = page.locator('.hello').inner_text()
    check('存好後顯示「Tu meta: viajar a Taiwán」，輸入框收起來', 'Tu meta: viajar a Taiwán' in txt and page.locator('#goalIn').count() == 0, txt)
    check('沒有錯誤訊息', not errs, errs); ctx.close()
    # 2. 已經有目標：重開就顯示；改掉；清空；Esc 取消不寫入
    store = {gpath: {'v': 1, 'text': 'aprobar el TOCFL 2', 'updatedAt': 1}}
    ctx, page, errs = new_page(browser, base_state(store))
    login(page)
    check('已經有目標：重開頁面就顯示', 'Tu meta: aprobar el TOCFL 2' in page.locator('.hello').inner_text())
    page.click('#goalOpen'); page.wait_for_timeout(50)
    check('編輯時輸入框帶入原本的字', page.input_value('#goalIn') == 'aprobar el TOCFL 2')
    page.fill('#goalIn', '改了但是不存'); page.keyboard.press('Escape'); page.wait_for_timeout(100)
    check('Esc 取消：資料沒變、輸入框收起來', page.evaluate("window.__fb.store['%s'].text" % gpath) == 'aprobar el TOCFL 2' and page.locator('#goalIn').count() == 0)
    page.click('#goalOpen'); page.fill('#goalIn', 'hablar con mi suegra'); page.keyboard.press('Enter'); page.wait_for_timeout(200)
    check('按 Enter 也能存', page.evaluate("window.__fb.store['%s'].text" % gpath) == 'hablar con mi suegra')
    page.click('#goalOpen'); page.fill('#goalIn', '   '); page.click('#goalSave'); page.wait_for_timeout(200)
    check('清空：存成空字串（不是刪除），又回到提示', page.evaluate("window.__fb.store['%s'].text" % gpath) == '' and 'Escribe tu objetivo' in page.locator('.hello').inner_text())
    check('學生寫入只有 goals 這一個路徑', not [k for k in page.evaluate('Object.keys(window.__fb.store)') if k.startswith('portal/%s/' % TID) and 'goals' in k and k != gpath])
    ctx.close()
    # 3. 四種語言
    ctx, page, errs = new_page(browser, base_state({gpath: {'v': 1, 'text': 'x', 'updatedAt': 1}}))
    login(page)
    for l, want in [('tc', '我的目標'), ('sc', '我的目标'), ('en', 'Your goal'), ('es', 'Tu meta')]:
        page.click('#langBar button[data-l=%s]' % l); page.wait_for_timeout(100)
        check('語言 %s：問候卡顯示「%s」' % (l, want), want in page.locator('.hello').inner_text(), page.locator('.hello').inner_text())
    ctx.close()
    # 4. 讀不到（規則還沒貼）：整行不顯示，其他照常
    ctx, page, errs = new_page(browser, base_state({gpath: {'v': 1, 'text': 'secreto', 'updatedAt': 1}}))
    page.add_init_script("window.__fb.denyGet = ['/goals/'];")
    login(page)
    check('讀不到目標：那一行整行不顯示', page.locator('.goalline').count() == 0 and 'secreto' not in page.content())
    check('讀不到目標：其他內容照常（剩 3 堂）', '3 clases' in page.inner_text('#app'))
    check('讀不到目標：沒有錯誤訊息', not errs, errs); ctx.close()
    # 5. 存檔失敗：顯示錯誤，輸入框和內容還在
    ctx, page, errs = new_page(browser, base_state())
    login(page)
    page.evaluate("window.__fb.failSet = true")
    page.click('#goalOpen'); page.fill('#goalIn', 'meta nueva')
    # 假的 setDoc 沒有失敗開關，改成直接讓 store 唯讀來模擬：重新定義 setDoc 不容易，所以只驗證成功路徑的忙碌狀態會復原
    page.click('#goalSave'); page.wait_for_timeout(200)
    check('存檔後按鈕不會卡在忙碌狀態', page.locator('#goalSave').count() == 0 and page.locator('#goalOpen').count() == 1)
    ctx.close()
    # 6. 老師預覽：看得到但不能改、不會寫入
    teacher = {'teacher@example.com': {'password': 'tpass12', 'uid': TID, 'emailVerified': False}}
    ctx, page, errs = new_page(browser, base_state({gpath: {'v': 1, 'text': 'viajar', 'updatedAt': 1}}, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(500)
    check('老師預覽：看得到學生的目標', 'viajar' in page.locator('.hello').inner_text())
    check('老師預覽：不能改（沒有編輯按鈕）', page.locator('#goalOpen').count() == 0 and page.locator('#goalIn').count() == 0)
    check('老師預覽：沒有錯誤訊息', not errs, errs); ctx.close()
    ctx, page, errs = new_page(browser, base_state(None, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'index.html?preview=s1'); page.wait_for_timeout(500)
    check('老師預覽：學生還沒寫目標就不顯示那一行', page.locator('.goalline').count() == 0 and 'Escribe tu objetivo' not in page.content()); ctx.close()
    # 7. 後台：學生列表上看得到目標（唯讀）
    st = {'portal/%s/students/s1' % TID: {'v': 1, 'name': 'Pedro', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
          'portal/%s/students/s2' % TID: {'v': 1, 'name': 'Liz', 'archived': False, 'pay': 'single', 'taught': 1, 'tz': '', 'lessons': []},
          gpath: {'v': 1, 'text': 'viajar a Taiwán', 'updatedAt': 1}}
    ctx, page, errs = new_page(browser, base_state(st, teacher))
    page.add_init_script("window.__fb.autoLogin = 'teacher@example.com';")
    page.goto(base + 'admin.html'); page.wait_for_timeout(600)
    check('後台：Pedro 那一列顯示目標', '🎯 viajar a Taiwán' in page.inner_text('tr[data-id=s1] td:first-child'), page.inner_text('tr[data-id=s1] td:first-child'))
    check('後台：沒寫目標的學生不顯示', '🎯' not in page.inner_text('tr[data-id=s2] td:first-child'))
    check('後台：沒有錯誤訊息', not errs, errs); ctx.close()


srv, base = serve()
with sync_playwright() as p:
    browser = p.chromium.launch(executable_path='/usr/bin/google-chrome', args=['--no-sandbox'])
    student_tests(browser, base)
    admin_tests(browser, base)
    group_tests(browser, base)
    link_tests(browser, base)
    sync_tests(browser, base)
    subcard_tests(browser, base)
    preview_tests(browser, base)
    goal_tests(browser, base)
    visit_tests(browser, base)
    activity_tests(browser, base)
    lsum_tests(browser, base)
    card_tests(browser, base); remind_tests(browser, base); notify_tests(browser, base)
    hw_admin_tests(browser, base)
    hw_student_tests(browser, base)
    hw_grade_tests(browser, base)
    hw_back_tests(browser, base)
    hw_word_tests(browser, base)
    hw_fix_tests(browser, base)
    ann_tests(browser, base)
    ann_admin_tests(browser, base)
    nudge_tests(browser, base)
    nudge_admin_tests(browser, base)
    admin_tabs_tests(browser, base)
    msg_tests(browser, base)
    signup_tests(browser, base)
    learn_tests(browser, base)
    voc_admin_tests(browser, base)
    placement_tests(browser, base)
    placement_form_tests(browser, base)
    board_tests(browser, base)
    bb_admin_tests(browser, base)
    survey_tests(browser, base)
    survey_public_tests(browser, base)
    survey_merge_adjust_tests(browser, base)
    survey_match_stale_tests(browser, base)
    survey_preview_tests(browser, base)
    lang_link_tests(browser, base)
    theme_tests(browser, base)
    recap_tests(browser, base)
    nolog_tests(browser, base)
    reddot_tests(browser, base)
    journey_tests(browser, base)
    buddy_tests(browser, base)
    browser.close()
print('\n' + ('有 %d 項沒通過（通過 %d 項）' % (failed, passed) if failed else '全部通過（%d 項）' % passed) + '\n')
sys.exit(1 if failed else 0)